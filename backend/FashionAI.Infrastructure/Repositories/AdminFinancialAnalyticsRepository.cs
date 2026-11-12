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
            .GroupBy(item => new { item.OccurredAt.Year, item.OccurredAt.Month, item.OccurredAt.Day })
            .Select(group => new { group.Key.Year, group.Key.Month, group.Key.Day, Count = group.LongCount() })
            .ToListAsync(cancellationToken);

        var daily = new Dictionary<DateTime, AdminFinancialDailyMetrics>();
        foreach (var item in impressions)
        {
            var date = new DateTime(item.Year, item.Month, item.Day, 0, 0, 0, DateTimeKind.Utc);
            daily[date] = new AdminFinancialDailyMetrics { PeriodStartUtc = date, ImpressionsCount = item.Count };
        }

        foreach (var item in clicks)
        {
            var date = new DateTime(item.Year, item.Month, item.Day, 0, 0, 0, DateTimeKind.Utc);
            daily.TryGetValue(date, out var previous);
            daily[date] = new AdminFinancialDailyMetrics
            {
                PeriodStartUtc = date,
                ImpressionsCount = previous?.ImpressionsCount ?? 0,
                PpcClicksCount = item.Count
            };
        }

        return daily.Values.OrderBy(item => item.PeriodStartUtc).ToList();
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
