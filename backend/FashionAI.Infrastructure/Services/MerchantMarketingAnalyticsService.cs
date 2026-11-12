using System.Globalization;
using System.Text;
using FashionAI.Core.DTOs.Analytics;
using FashionAI.Core.Interfaces;

namespace FashionAI.Infrastructure.Services;

public sealed class MerchantMarketingAnalyticsService(
    IMerchantMarketingAnalyticsRepository analyticsRepository) : IMerchantMarketingAnalyticsService
{
    private const decimal AssumedConversionRate = 0.05m;

    public async Task<MerchantMarketingAnalyticsResponse?> GetAsync(
        int userId,
        GetMerchantMarketingAnalyticsRequest request,
        CancellationToken cancellationToken)
    {
        var merchantId = await analyticsRepository.FindMerchantIdByOwnerAsync(userId, cancellationToken);
        if (merchantId is null) return null;

        var fromUtc = request.FromUtc.UtcDateTime;
        var toUtc = request.ToUtc.UtcDateTime;
        var granularity = NormalizeGranularity(request.Granularity, request.FromUtc, request.ToUtc);

        var dailyAggregates = await analyticsRepository.GetDailyAggregatesAsync(merchantId.Value, fromUtc, toUtc, cancellationToken);
        var productRows = await analyticsRepository.GetProductRowsAsync(merchantId.Value, fromUtc, toUtc, cancellationToken);
        var campaignRows = await analyticsRepository.GetCampaignRowsAsync(merchantId.Value, fromUtc, toUtc, cancellationToken);
        var revenueData = await analyticsRepository.GetRevenueEstimateDataAsync(merchantId.Value, fromUtc, toUtc, cancellationToken);

        var sponsoredImpressions = dailyAggregates.Sum(item => item.ImpressionsCount);
        var clicks = dailyAggregates.Sum(item => item.ClicksCount);
        var ctr = sponsoredImpressions == 0 ? 0 : (double)clicks / sponsoredImpressions * 100;
        var estimatedRevenue = revenueData.AverageProductPriceVnd is null
            ? (decimal?)null
            : decimal.Round(revenueData.EligibleClicksCount * AssumedConversionRate * revenueData.AverageProductPriceVnd.Value, 2, MidpointRounding.AwayFromZero);

        return new MerchantMarketingAnalyticsResponse
        {
            Period = new ReportPeriodDto
            {
                FromUtc = request.FromUtc.ToUniversalTime(),
                ToUtc = request.ToUtc.ToUniversalTime(),
                Granularity = granularity
            },
            Tab = request.Tab.ToLowerInvariant(),
            Kpis = new MarketingKpiDto
            {
                SponsoredImpressionsCount = sponsoredImpressions,
                StoreClicksCount = clicks,
                CtrPercent = ctr,
                OrganicImpressionsCount = null,
                TotalImpressionsCount = null,
                EstimatedRevenueVnd = estimatedRevenue,
                IsRevenueEstimated = true,
                RevenueAssumptions = new RevenueAssumptionsDto
                {
                    AssumedConversionRatePercent = AssumedConversionRate * 100,
                    AverageProductPriceVnd = revenueData.AverageProductPriceVnd,
                    EligibleClicksCount = revenueData.EligibleClicksCount,
                    Formula = "Eligible product clicks × 5% assumed conversion rate × average linked product price (VND)."
                }
            },
            CtrTrend = BuildTrend(dailyAggregates, request.FromUtc, request.ToUtc, granularity),
            Products = ToPage(productRows, request.Page, request.PageSize),
            Campaigns = ToPage(campaignRows, request.Page, request.PageSize),
            FormulaExplanation = new RevenueFormulaDto
            {
                Formula = "Eligible product clicks × assumed conversion rate × average linked product price.",
                Explanation = estimatedRevenue is null
                    ? "Chưa có lượt nhấp được liên kết với sản phẩm VND trong kỳ báo cáo để tính mức ước tính."
                    : $"Ước tính dùng tỷ lệ chuyển đổi giả định 5% và giá sản phẩm VND bình quân {revenueData.AverageProductPriceVnd:N0} đ.",
                Disclaimer = "Đây là số liệu mô phỏng từ lượt nhấp, không phải doanh thu hoặc đơn hàng đã xác minh từ Shopee/Lazada."
            }
        };
    }

    public async Task<ExportMerchantMarketingReportResponse?> ExportAsync(
        int userId,
        ExportMerchantMarketingReportRequest request,
        CancellationToken cancellationToken)
    {
        var analytics = await GetAsync(userId, new GetMerchantMarketingAnalyticsRequest
        {
            FromUtc = request.FromUtc,
            ToUtc = request.ToUtc,
            Tab = "overview",
            Page = 1,
            PageSize = int.MaxValue
        }, cancellationToken);
        if (analytics is null) return null;

        var csv = BuildCsv(analytics, request.Scope);
        var bytes = Encoding.UTF8.GetPreamble().Concat(Encoding.UTF8.GetBytes(csv)).ToArray();
        return new ExportMerchantMarketingReportResponse
        {
            FileName = $"fashionai-marketing-{request.FromUtc:yyyyMMdd}-{request.ToUtc:yyyyMMdd}.csv",
            ContentType = "text/csv; charset=utf-8",
            ContentBase64 = Convert.ToBase64String(bytes)
        };
    }

    private static string NormalizeGranularity(string? requested, DateTimeOffset fromUtc, DateTimeOffset toUtc)
    {
        if (!string.IsNullOrWhiteSpace(requested)) return requested.ToLowerInvariant();
        var days = (toUtc - fromUtc).TotalDays;
        return days <= 31 ? "day" : days <= 180 ? "week" : "month";
    }

    private static List<CtrTrendPointDto> BuildTrend(
        IReadOnlyCollection<MarketingDailyAggregate> dailyAggregates,
        DateTimeOffset fromUtc,
        DateTimeOffset toUtc,
        string granularity)
    {
        var daily = dailyAggregates.ToDictionary(item => item.DateUtc.Date);
        var points = new List<CtrTrendPointDto>();
        var bucketStart = GetBucketStart(fromUtc.UtcDateTime.Date, granularity);

        while (bucketStart < toUtc.UtcDateTime)
        {
            var nextBucket = GetNextBucket(bucketStart, granularity);
            var impressions = 0L;
            var clicks = 0L;
            for (var date = bucketStart; date < nextBucket && date < toUtc.UtcDateTime; date = date.AddDays(1))
            {
                if (!daily.TryGetValue(date.Date, out var metrics)) continue;
                impressions += metrics.ImpressionsCount;
                clicks += metrics.ClicksCount;
            }
            points.Add(new CtrTrendPointDto
            {
                Date = new DateTimeOffset(bucketStart, TimeSpan.Zero),
                ImpressionsCount = impressions,
                ClicksCount = clicks,
                CtrPercent = impressions == 0 ? 0 : (double)clicks / impressions * 100
            });
            bucketStart = nextBucket;
        }

        return points;
    }

    private static DateTime GetBucketStart(DateTime date, string granularity) => granularity switch
    {
        "week" => date.AddDays(-(((int)date.DayOfWeek + 6) % 7)),
        "month" => new DateTime(date.Year, date.Month, 1, 0, 0, 0, DateTimeKind.Utc),
        _ => date
    };

    private static DateTime GetNextBucket(DateTime date, string granularity) => granularity switch
    {
        "week" => date.AddDays(7),
        "month" => date.AddMonths(1),
        _ => date.AddDays(1)
    };

    private static PagedResult<T> ToPage<T>(IReadOnlyCollection<T> items, int page, int pageSize) => new()
    {
        Page = page,
        PageSize = pageSize,
        TotalCount = items.Count,
        Items = (long)(page - 1) * pageSize >= items.Count
            ? []
            : items.Skip((int)((long)(page - 1) * pageSize)).Take(pageSize).ToList()
    };

    private static string BuildCsv(MerchantMarketingAnalyticsResponse report, string scope)
    {
        var builder = new StringBuilder();
        if (scope.Equals("all", StringComparison.OrdinalIgnoreCase))
        {
            builder.AppendLine("Metric,Value");
            builder.AppendLine($"Sponsored impressions,{report.Kpis.SponsoredImpressionsCount}");
            builder.AppendLine($"Store clicks,{report.Kpis.StoreClicksCount}");
            builder.AppendLine($"CTR percent,{report.Kpis.CtrPercent.ToString("0.####", CultureInfo.InvariantCulture)}");
            builder.AppendLine($"Estimated revenue VND,{report.Kpis.EstimatedRevenueVnd?.ToString(CultureInfo.InvariantCulture) ?? "N/A"}");
            builder.AppendLine();
        }

        if (scope.Equals("all", StringComparison.OrdinalIgnoreCase) || scope.Equals("products", StringComparison.OrdinalIgnoreCase))
        {
            builder.AppendLine("ProductId,ProductName,Impressions,Clicks,CTRPercent,StorePlatform,ExternalUrl");
            foreach (var item in report.Products.Items)
                builder.AppendLine(string.Join(',', item.ProductId, Csv(item.ProductName), item.ImpressionsCount, item.ClicksCount,
                    item.CtrPercent.ToString("0.####", CultureInfo.InvariantCulture), Csv(item.StorePlatform ?? ""), Csv(item.ExternalUrl)));
            builder.AppendLine();
        }

        if (scope.Equals("all", StringComparison.OrdinalIgnoreCase) || scope.Equals("campaigns", StringComparison.OrdinalIgnoreCase))
        {
            builder.AppendLine("CampaignId,CampaignName,Source,Status,StartAt,EndAt,Impressions,Clicks,CTRPercent");
            foreach (var item in report.Campaigns.Items)
                builder.AppendLine(string.Join(',', item.CampaignId, Csv(item.CampaignName), Csv(item.Source), Csv(item.Status),
                    item.StartAt.ToString("O", CultureInfo.InvariantCulture), item.EndAt.ToString("O", CultureInfo.InvariantCulture),
                    item.ImpressionsCount, item.ClicksCount, item.CtrPercent.ToString("0.####", CultureInfo.InvariantCulture)));
        }

        return builder.ToString();
    }

    private static string Csv(string value)
    {
        var safeValue = value.Length > 0 && "=+-@\t\r".Contains(value[0]) ? $"'{value}" : value;
        return $"\"{safeValue.Replace("\"", "\"\"", StringComparison.Ordinal)}\"";
    }
}
