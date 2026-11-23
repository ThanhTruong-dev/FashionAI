using FashionAI.Core.DTOs.Admin.Financial;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Repositories;

public sealed class AdminFinancialAnalyticsRepository(AppDbContext dbContext) : IAdminFinancialAnalyticsRepository
{
    public async Task<List<AdminFinancialDailyMetrics>> GetDailyMetricsAsync(
        DateTime fromUtc,
        DateTime toUtc,
        CancellationToken cancellationToken)
    {
        var impressions = await dbContext.CampaignImpressions.AsNoTracking()
            .Where(item => item.OccurredAt >= fromUtc && item.OccurredAt < toUtc)
            .GroupBy(item => new { item.OccurredAt.Year, item.OccurredAt.Month, item.OccurredAt.Day })
            .Select(group => new { group.Key.Year, group.Key.Month, group.Key.Day, Count = group.LongCount() })
            .ToListAsync(cancellationToken);

        var clicks = await dbContext.CampaignClicks.AsNoTracking()
            .Where(item => item.OccurredAt >= fromUtc && item.OccurredAt < toUtc)
            .Select(item => new
            {
                item.OccurredAt.Year,
                item.OccurredAt.Month,
                item.OccurredAt.Day,
                Placement = item.Campaign.PlacementLocation
            })
            .ToListAsync(cancellationToken);

        var paidOrders = await dbContext.PaymentOrders.AsNoTracking()
            .Where(order => order.Status == "Paid" && (order.PaidAt ?? order.CreatedAt) >= fromUtc && (order.PaidAt ?? order.CreatedAt) < toUtc)
            .Select(order => new
            {
                Timestamp = order.PaidAt ?? order.CreatedAt,
                order.Amount,
                order.PackageCode
            })
            .ToListAsync(cancellationToken);

        var daily = new Dictionary<DateTime, AdminFinancialDailyMetrics>();
        foreach (var item in impressions)
        {
            var date = new DateTime(item.Year, item.Month, item.Day, 0, 0, 0, DateTimeKind.Utc);
            daily[date] = new AdminFinancialDailyMetrics { PeriodStartUtc = date, ImpressionsCount = item.Count };
        }

        foreach (var group in clicks.GroupBy(c => new DateTime(c.Year, c.Month, c.Day, 0, 0, 0, DateTimeKind.Utc)))
        {
            var date = group.Key;
            daily.TryGetValue(date, out var previous);
            var clickCount = group.LongCount();
            daily[date] = new AdminFinancialDailyMetrics
            {
                PeriodStartUtc = date,
                ImpressionsCount = previous?.ImpressionsCount ?? 0,
                PpcClicksCount = clickCount,
                AdvertisingRevenueVnd = previous?.AdvertisingRevenueVnd ?? 0m,
                InFeedAdRevenueVnd = previous?.InFeedAdRevenueVnd ?? 0m,
                TopNAiAdRevenueVnd = previous?.TopNAiAdRevenueVnd ?? 0m,
                VipRevenueVnd = previous?.VipRevenueVnd ?? 0m
            };
        }

        foreach (var group in paidOrders.GroupBy(o => new DateTime(o.Timestamp.Year, o.Timestamp.Month, o.Timestamp.Day, 0, 0, 0, DateTimeKind.Utc)))
        {
            var date = group.Key;
            daily.TryGetValue(date, out var previous);
            var vipRev = group.Where(o => !o.PackageCode.StartsWith("campaign:", StringComparison.OrdinalIgnoreCase)).Sum(o => o.Amount);
            var campaignOrderRev = group.Where(o => o.PackageCode.StartsWith("campaign:", StringComparison.OrdinalIgnoreCase)).Sum(o => o.Amount);
            var inFeedShare = Math.Round(campaignOrderRev / 2m, 0, MidpointRounding.AwayFromZero);
            var aiShare = campaignOrderRev - inFeedShare;
            daily[date] = new AdminFinancialDailyMetrics
            {
                PeriodStartUtc = date,
                ImpressionsCount = previous?.ImpressionsCount ?? 0,
                PpcClicksCount = previous?.PpcClicksCount ?? 0,
                AdvertisingRevenueVnd = (previous?.AdvertisingRevenueVnd ?? 0m) + campaignOrderRev,
                InFeedAdRevenueVnd = (previous?.InFeedAdRevenueVnd ?? 0m) + inFeedShare,
                TopNAiAdRevenueVnd = (previous?.TopNAiAdRevenueVnd ?? 0m) + aiShare,
                VipRevenueVnd = (previous?.VipRevenueVnd ?? 0m) + vipRev
            };
        }

        return daily.Values.OrderBy(item => item.PeriodStartUtc).ToList();
    }

    public async Task<PagedResult<RevenueTransactionRowDto>> GetTransactionsAsync(
        DateTime fromUtc,
        DateTime toUtc,
        int page,
        int pageSize,
        CancellationToken cancellationToken)
    {
        var safePage = Math.Max(1, page);
        var safePageSize = Math.Clamp(pageSize, 1, 100);

        var rawOrders = await dbContext.PaymentOrders.AsNoTracking()
            .Where(order => (order.PaidAt ?? order.CreatedAt) >= fromUtc && (order.PaidAt ?? order.CreatedAt) < toUtc)
            .Select(order => new
            {
                order.Code,
                order.PackageCode,
                PayerName = dbContext.UserProfiles.Where(p => p.UserId == order.UserId).Select(p => p.DisplayName).FirstOrDefault()
                    ?? order.User.Username,
                order.Amount,
                order.BankCode,
                order.Status,
                Timestamp = order.PaidAt ?? order.CreatedAt
            })
            .ToListAsync(cancellationToken);

        var paymentOrderRows = rawOrders.Select(order =>
        {
            var isCampaign = order.PackageCode.StartsWith("campaign:", StringComparison.OrdinalIgnoreCase);
            int? parsedCampaignId = isCampaign && int.TryParse(order.PackageCode["campaign:".Length..], out var cid) ? cid : null;
            return new RevenueTransactionRowDto
            {
                TransactionCode = order.Code,
                RevenueType = isCampaign ? "advertising" : "vip",
                PayerName = order.PayerName,
                PayerRole = isCampaign ? "Merchant" : "Shopper",
                AmountVnd = order.Amount,
                PaymentMethod = $"SePay VietQR ({order.BankCode})",
                Status = order.Status.ToLowerInvariant(),
                CreatedAtUtc = new DateTimeOffset(DateTime.SpecifyKind(order.Timestamp, DateTimeKind.Utc)),
                CampaignId = parsedCampaignId
            };
        }).ToList();

        var combined = paymentOrderRows
            .OrderByDescending(row => row.CreatedAtUtc)
            .ToList();

        return new PagedResult<RevenueTransactionRowDto>
        {
            Page = safePage,
            PageSize = safePageSize,
            TotalCount = combined.Count,
            Items = combined.Skip((safePage - 1) * safePageSize).Take(safePageSize).ToList()
        };
    }

    public async Task<List<AdminMerchantAdMetrics>> GetTopMerchantMetricsAsync(
        DateTime fromUtc,
        DateTime toUtc,
        int limit,
        CancellationToken cancellationToken)
    {
        var campaignTotals = await dbContext.Campaigns.AsNoTracking()
            .Where(campaign => campaign.StartAt < toUtc && campaign.EndAt >= fromUtc)
            .GroupBy(campaign => new { campaign.MerchantId, campaign.Merchant.ShopName })
            .Select(group => new
            {
                group.Key.MerchantId,
                MerchantName = group.Key.ShopName,
                CampaignBudgetTotalVnd = group.Sum(campaign => campaign.MaxBudget),
                CampaignCount = group.Count()
            })
            .ToListAsync(cancellationToken);

        var clickTotals = await dbContext.CampaignClicks.AsNoTracking()
            .Where(click => click.OccurredAt >= fromUtc && click.OccurredAt < toUtc)
            .GroupBy(click => click.Campaign.MerchantId)
            .Select(group => new { MerchantId = group.Key, Count = group.LongCount() })
            .ToDictionaryAsync(item => item.MerchantId, item => item.Count, cancellationToken);

        return campaignTotals
            .Select(item => new AdminMerchantAdMetrics
            {
                MerchantId = item.MerchantId,
                MerchantName = item.MerchantName,
                CampaignBudgetTotalVnd = item.CampaignBudgetTotalVnd,
                CampaignCount = item.CampaignCount,
                PpcClicksCount = clickTotals.GetValueOrDefault(item.MerchantId)
            })
            .OrderByDescending(item => item.CampaignBudgetTotalVnd)
            .ThenByDescending(item => item.PpcClicksCount)
            .Take(limit)
            .ToList();
    }
}
