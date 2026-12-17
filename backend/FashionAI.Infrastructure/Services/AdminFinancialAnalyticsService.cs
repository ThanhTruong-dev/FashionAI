using System.Globalization;
using System.Text;
using FashionAI.Core.DTOs.Admin.Financial;
using FashionAI.Core.Interfaces;

namespace FashionAI.Infrastructure.Services;

public sealed class AdminFinancialAnalyticsService(IAdminFinancialAnalyticsRepository analyticsRepository)
    : IAdminFinancialAnalyticsService
{
    public Task<AdminFinancialAnalyticsResponse> GetAsync(
        GetAdminFinancialAnalyticsRequest request,
        CancellationToken cancellationToken) =>
        GetReportAsync(request, includeTransactions: true, cancellationToken);

    private async Task<AdminFinancialAnalyticsResponse> GetReportAsync(
        GetAdminFinancialAnalyticsRequest request,
        bool includeTransactions,
        CancellationToken cancellationToken)
    {
        var fromUtc = request.FromUtc.UtcDateTime;
        var toUtc = request.ToUtc.UtcDateTime;
        var periodDuration = toUtc > fromUtc ? toUtc - fromUtc : TimeSpan.FromDays(30);
        var prevFromUtc = fromUtc - periodDuration;

        var dailyMetrics = await analyticsRepository.GetDailyMetricsAsync(fromUtc, toUtc, cancellationToken);
        var prevDailyMetrics = await analyticsRepository.GetDailyMetricsAsync(prevFromUtc, fromUtc, cancellationToken);
        var merchantMetrics = await analyticsRepository.GetTopMerchantMetricsAsync(fromUtc, toUtc, 10, cancellationToken);
        var transactions = includeTransactions
            ? await analyticsRepository.GetTransactionsAsync(
                fromUtc, toUtc, request.RevenueType, request.Search, request.Page, request.PageSize, cancellationToken)
            : new PagedResult<RevenueTransactionRowDto>();

        var ctrTrend = BuildCtrTrend(dailyMetrics, fromUtc, toUtc, request.Granularity);
        var impressions = dailyMetrics.Sum(item => item.ImpressionsCount);
        var clicks = dailyMetrics.Sum(item => item.PpcClicksCount);

        var adRevenue = dailyMetrics.Sum(item => item.AdvertisingRevenueVnd);
        var vipRevenue = dailyMetrics.Sum(item => item.VipRevenueVnd);
        var totalRevenue = adRevenue + vipRevenue;

        var prevTotalRevenue = prevDailyMetrics.Sum(item => item.AdvertisingRevenueVnd + item.VipRevenueVnd);
        double? revenueGrowthPercent = prevTotalRevenue > 0m
            ? Math.Round((double)((totalRevenue - prevTotalRevenue) / prevTotalRevenue * 100m), 2)
            : (totalRevenue > 0m ? 100.0 : 0.0);

        double? ShareOf(decimal part) => totalRevenue > 0m
            ? Math.Round((double)(part / totalRevenue * 100m), 2)
            : 0.0;

        return new AdminFinancialAnalyticsResponse
        {
            Period = new FinancialReportPeriodDto
            {
                FromUtc = request.FromUtc.ToUniversalTime(),
                ToUtc = request.ToUtc.ToUniversalTime(),
                Granularity = request.Granularity.ToLowerInvariant()
            },
            Tab = request.Tab.ToLowerInvariant(),
            Kpis = new FinancialKpiDto
            {
                TotalRevenueVnd = totalRevenue,
                AdvertisingRevenueVnd = adRevenue,
                VipSubscriptionRevenueVnd = vipRevenue,
                PaidVipOrderCount = dailyMetrics.Sum(item => item.PaidVipOrderCount),
                AffiliateClicksCount = clicks,
                RevenueGrowthPercent = revenueGrowthPercent,
                IsRevenueVerified = true
            },
            RevenueTrend = BuildRevenueTrend(dailyMetrics, fromUtc, toUtc, request.Granularity),
            RevenueBreakdown =
            [
                new RevenueBreakdownItemDto
                {
                    Source = "campaign_boost",
                    RevenueVnd = adRevenue,
                    SharePercent = ShareOf(adRevenue)
                },
                new RevenueBreakdownItemDto
                {
                    Source = "vip",
                    RevenueVnd = vipRevenue,
                    SharePercent = ShareOf(vipRevenue)
                }
            ],
            CtrAnalytics = request.Tab.Equals("ctr", StringComparison.OrdinalIgnoreCase)
                ? new CtrAnalyticsDto
                {
                    ImpressionsCount = impressions,
                    PpcClicksCount = clicks,
                    CtrPercent = impressions == 0 ? 0 : (double)clicks / impressions * 100,
                    Trend = ctrTrend
                }
                : null,
            Transactions = transactions,
            TopMerchants = merchantMetrics.Select(item => new TopSpendingMerchantDto
            {
                MerchantId = item.MerchantId,
                MerchantName = item.MerchantName,
                CampaignBudgetTotalVnd = item.CampaignBudgetTotalVnd,
                CampaignCount = item.CampaignCount,
                PpcClicksCount = item.PpcClicksCount
            }).ToList(),
            DataAvailabilityNote = "Doanh thu quảng cáo Boost và gói VIP được tính từ các đơn tương ứng đã thanh toán. Lượt nhấp quảng cáo được ghi nhận trong thống kê CTR."
        };
    }

    public async Task<ExportAdminFinancialReportResponse> ExportAsync(
        ExportAdminFinancialReportRequest request,
        CancellationToken cancellationToken)
    {
        var scope = request.Scope.ToLowerInvariant();
        var analytics = scope == "transactions" ? new AdminFinancialAnalyticsResponse() : await GetReportAsync(new GetAdminFinancialAnalyticsRequest
        {
            FromUtc = request.FromUtc,
            ToUtc = request.ToUtc,
            Granularity = "day",
            Tab = "ctr"
        }, includeTransactions: false, cancellationToken);

        var transactions = scope is "all" or "transactions"
            ? await analyticsRepository.GetAllTransactionsAsync(
                request.FromUtc.UtcDateTime, request.ToUtc.UtcDateTime, request.RevenueType, request.Search, cancellationToken)
            : [];

        var csv = BuildCsv(analytics, transactions, scope);
        var bytes = Encoding.UTF8.GetPreamble().Concat(Encoding.UTF8.GetBytes(csv)).ToArray();
        return new ExportAdminFinancialReportResponse
        {
            FileName = $"fashionai-financial-{request.FromUtc:yyyyMMdd}-{request.ToUtc:yyyyMMdd}.csv",
            ContentBase64 = Convert.ToBase64String(bytes)
        };
    }

    private static List<CtrTrendPointDto> BuildCtrTrend(
        IReadOnlyCollection<AdminFinancialDailyMetrics> dailyMetrics,
        DateTime fromUtc,
        DateTime toUtc,
        string granularity)
    {
        var byDate = dailyMetrics.ToDictionary(item => item.PeriodStartUtc.Date);
        var points = new List<CtrTrendPointDto>();
        var bucketStart = GetBucketStart(fromUtc.Date, granularity);

        while (bucketStart < toUtc)
        {
            var nextBucket = GetNextBucket(bucketStart, granularity);
            var impressions = 0L;
            var clicks = 0L;
            for (var date = bucketStart; date < nextBucket && date < toUtc; date = date.AddDays(1))
            {
                if (!byDate.TryGetValue(date.Date, out var metrics)) continue;
                impressions += metrics.ImpressionsCount;
                clicks += metrics.PpcClicksCount;
            }

            points.Add(new CtrTrendPointDto
            {
                PeriodStartUtc = new DateTimeOffset(bucketStart, TimeSpan.Zero),
                ImpressionsCount = impressions,
                PpcClicksCount = clicks,
                CtrPercent = impressions == 0 ? 0 : (double)clicks / impressions * 100
            });
            bucketStart = nextBucket;
        }

        return points;
    }

    private static List<RevenueTrendPointDto> BuildRevenueTrend(
        IReadOnlyCollection<AdminFinancialDailyMetrics> dailyMetrics,
        DateTime fromUtc,
        DateTime toUtc,
        string granularity)
    {
        var byDate = dailyMetrics.ToDictionary(item => item.PeriodStartUtc.Date);
        var points = new List<RevenueTrendPointDto>();
        var bucketStart = GetBucketStart(fromUtc.Date, granularity);
        while (bucketStart < toUtc)
        {
            var nextBucket = GetNextBucket(bucketStart, granularity);
            var adRev = 0m;
            var vipRev = 0m;
            for (var date = bucketStart; date < nextBucket && date < toUtc; date = date.AddDays(1))
            {
                if (!byDate.TryGetValue(date.Date, out var metrics)) continue;
                adRev += metrics.AdvertisingRevenueVnd;
                vipRev += metrics.VipRevenueVnd;
            }

            points.Add(new RevenueTrendPointDto
            {
                PeriodStartUtc = new DateTimeOffset(bucketStart, TimeSpan.Zero),
                AdvertisingRevenueVnd = adRev,
                VipRevenueVnd = vipRev,
                TotalRevenueVnd = adRev + vipRev
            });
            bucketStart = nextBucket;
        }
        return points;
    }

    private static DateTime GetBucketStart(DateTime date, string granularity) => granularity.ToLowerInvariant() switch
    {
        "week" => date.AddDays(-(((int)date.DayOfWeek + 6) % 7)),
        "month" => new DateTime(date.Year, date.Month, 1, 0, 0, 0, DateTimeKind.Utc),
        _ => date
    };

    private static DateTime GetNextBucket(DateTime date, string granularity) => granularity.ToLowerInvariant() switch
    {
        "week" => date.AddDays(7),
        "month" => date.AddMonths(1),
        _ => date.AddDays(1)
    };

    private static string BuildCsv(
        AdminFinancialAnalyticsResponse report,
        IReadOnlyList<RevenueTransactionRowDto> transactions,
        string scope)
    {
        var builder = new StringBuilder();
        if (scope == "all")
        {
            builder.AppendLine("Metric,Value");
            builder.AppendLine($"Total revenue VND,{report.Kpis.TotalRevenueVnd?.ToString(CultureInfo.InvariantCulture) ?? "N/A"}");
            builder.AppendLine($"Advertising revenue VND,{report.Kpis.AdvertisingRevenueVnd?.ToString(CultureInfo.InvariantCulture) ?? "N/A"}");
            builder.AppendLine($"VIP revenue VND,{report.Kpis.VipSubscriptionRevenueVnd?.ToString(CultureInfo.InvariantCulture) ?? "N/A"}");
            builder.AppendLine($"Affiliate clicks,{report.Kpis.AffiliateClicksCount}");
            builder.AppendLine();
        }

        if (scope is "all" or "transactions")
        {
            builder.AppendLine("TransactionCode,RevenueType,Payer,AmountVND,PaymentMethod,Status,CreatedAtUtc");
            foreach (var tx in transactions)
            {
                builder.AppendLine($"{Csv(tx.TransactionCode ?? "")},{Csv(tx.RevenueType)},{Csv(tx.PayerName)},{tx.AmountVnd?.ToString(CultureInfo.InvariantCulture) ?? "0"},{Csv(tx.PaymentMethod ?? "")},{Csv(tx.Status ?? "")},{tx.CreatedAtUtc:O}");
            }
            builder.AppendLine();
        }

        if (scope is "all" or "merchants")
        {
            builder.AppendLine("MerchantId,MerchantName,CampaignBudgetTotalVND,CampaignCount,PpcClicks");
            foreach (var merchant in report.TopMerchants)
                builder.AppendLine($"{merchant.MerchantId},{Csv(merchant.MerchantName)},{merchant.CampaignBudgetTotalVnd?.ToString(CultureInfo.InvariantCulture) ?? "N/A"},{merchant.CampaignCount},{merchant.PpcClicksCount}");
            builder.AppendLine();
        }

        if (scope is "all" or "ctr")
        {
            builder.AppendLine("PeriodStartUtc,Impressions,PpcClicks,CtrPercent");
            foreach (var point in report.CtrAnalytics?.Trend ?? [])
                builder.AppendLine($"{point.PeriodStartUtc:O},{point.ImpressionsCount},{point.PpcClicksCount},{point.CtrPercent.ToString("0.####", CultureInfo.InvariantCulture)}");
        }

        return builder.ToString();
    }

    private static string Csv(string value) => $"\"{value.Replace("\"", "\"\"", StringComparison.Ordinal)}\"";
}
