using FashionAI.Core.DTOs.Analytics;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Repositories;

public sealed class MerchantMarketingAnalyticsRepository(AppDbContext dbContext) : IMerchantMarketingAnalyticsRepository
{
    public Task<int?> FindMerchantIdByOwnerAsync(int userId, CancellationToken cancellationToken) =>
        dbContext.Merchants.AsNoTracking()
            .Where(merchant => merchant.OwnerUserId == userId)
            .Select(merchant => (int?)merchant.Id)
            .SingleOrDefaultAsync(cancellationToken);

    public async Task<List<MarketingDailyAggregate>> GetDailyAggregatesAsync(
        int merchantId,
        DateTime fromUtc,
        DateTime toUtc,
        CancellationToken cancellationToken)
    {
        var impressions = await dbContext.CampaignImpressions.AsNoTracking()
            .Where(item => item.Campaign.MerchantId == merchantId && item.OccurredAt >= fromUtc && item.OccurredAt < toUtc)
            .GroupBy(item => new { item.OccurredAt.Year, item.OccurredAt.Month, item.OccurredAt.Day })
            .Select(group => new { group.Key.Year, group.Key.Month, group.Key.Day, Count = group.LongCount() })
            .ToListAsync(cancellationToken);
        var clicks = await dbContext.CampaignClicks.AsNoTracking()
            .Where(item => item.Campaign.MerchantId == merchantId && item.OccurredAt >= fromUtc && item.OccurredAt < toUtc)
            .GroupBy(item => new { item.OccurredAt.Year, item.OccurredAt.Month, item.OccurredAt.Day })
            .Select(group => new { group.Key.Year, group.Key.Month, group.Key.Day, Count = group.LongCount() })
            .ToListAsync(cancellationToken);

        var daily = new Dictionary<DateTime, MarketingDailyAggregate>();
        foreach (var item in impressions)
        {
            var date = new DateTime(item.Year, item.Month, item.Day, 0, 0, 0, DateTimeKind.Utc);
            daily[date] = new MarketingDailyAggregate { DateUtc = date, ImpressionsCount = item.Count };
        }
        foreach (var item in clicks)
        {
            var date = new DateTime(item.Year, item.Month, item.Day, 0, 0, 0, DateTimeKind.Utc);
            daily.TryGetValue(date, out var previous);
            daily[date] = new MarketingDailyAggregate
            {
                DateUtc = date,
                ImpressionsCount = previous?.ImpressionsCount ?? 0,
                ClicksCount = item.Count
            };
        }

        return daily.Values.OrderBy(item => item.DateUtc).ToList();
    }

    public async Task<List<ProductMarketingRowDto>> GetProductRowsAsync(
        int merchantId,
        DateTime fromUtc,
        DateTime toUtc,
        CancellationToken cancellationToken)
    {
        var impressionCounts = await dbContext.CampaignImpressions.AsNoTracking()
            .Where(item => item.Campaign.MerchantId == merchantId && item.ProductId.HasValue && item.OccurredAt >= fromUtc && item.OccurredAt < toUtc)
            .GroupBy(item => item.ProductId!.Value)
            .Select(group => new { ProductId = group.Key, Count = group.LongCount() })
            .ToDictionaryAsync(item => item.ProductId, item => item.Count, cancellationToken);
        var clickCounts = await dbContext.CampaignClicks.AsNoTracking()
            .Where(item => item.Campaign.MerchantId == merchantId && item.ProductId.HasValue && item.OccurredAt >= fromUtc && item.OccurredAt < toUtc)
            .GroupBy(item => item.ProductId!.Value)
            .Select(group => new { ProductId = group.Key, Count = group.LongCount() })
            .ToDictionaryAsync(item => item.ProductId, item => item.Count, cancellationToken);
        var products = await dbContext.Products.AsNoTracking()
            .Where(product => product.MerchantId == merchantId)
            .Select(product => new { product.Id, product.Name, product.ExternalUrl })
            .ToListAsync(cancellationToken);

        return products.Select(product =>
        {
            impressionCounts.TryGetValue(product.Id, out var impressions);
            clickCounts.TryGetValue(product.Id, out var clicks);
            return new ProductMarketingRowDto
            {
                ProductId = product.Id,
                ProductName = product.Name,
                ImpressionsCount = impressions,
                ClicksCount = clicks,
                CtrPercent = impressions == 0 ? 0 : (double)clicks / impressions * 100,
                ExternalUrl = product.ExternalUrl,
                StorePlatform = GetStorePlatform(product.ExternalUrl)
            };
        })
        .OrderByDescending(item => item.ClicksCount)
        .ThenByDescending(item => item.ImpressionsCount)
        .ThenBy(item => item.ProductName)
        .ToList();
    }

    public async Task<List<CampaignMarketingRowDto>> GetCampaignRowsAsync(
        int merchantId,
        DateTime fromUtc,
        DateTime toUtc,
        CancellationToken cancellationToken)
    {
        var impressionCounts = await dbContext.CampaignImpressions.AsNoTracking()
            .Where(item => item.Campaign.MerchantId == merchantId && item.OccurredAt >= fromUtc && item.OccurredAt < toUtc)
            .GroupBy(item => item.CampaignId)
            .Select(group => new { CampaignId = group.Key, Count = group.LongCount() })
            .ToDictionaryAsync(item => item.CampaignId, item => item.Count, cancellationToken);
        var clickCounts = await dbContext.CampaignClicks.AsNoTracking()
            .Where(item => item.Campaign.MerchantId == merchantId && item.OccurredAt >= fromUtc && item.OccurredAt < toUtc)
            .GroupBy(item => item.CampaignId)
            .Select(group => new { CampaignId = group.Key, Count = group.LongCount() })
            .ToDictionaryAsync(item => item.CampaignId, item => item.Count, cancellationToken);
        var campaigns = await dbContext.Campaigns.AsNoTracking()
            .Where(campaign => campaign.MerchantId == merchantId)
            .Select(campaign => new { campaign.Id, campaign.Name, campaign.Status, campaign.StartAt, campaign.EndAt })
            .ToListAsync(cancellationToken);

        return campaigns.Select(campaign =>
        {
            impressionCounts.TryGetValue(campaign.Id, out var impressions);
            clickCounts.TryGetValue(campaign.Id, out var clicks);
            return new CampaignMarketingRowDto
            {
                CampaignId = campaign.Id,
                CampaignName = campaign.Name,
                Status = campaign.Status,
                StartAt = campaign.StartAt,
                EndAt = campaign.EndAt,
                Source = "Sponsored",
                ImpressionsCount = impressions,
                ClicksCount = clicks,
                CtrPercent = impressions == 0 ? 0 : (double)clicks / impressions * 100
            };
        })
        .OrderByDescending(item => item.ClicksCount)
        .ThenByDescending(item => item.ImpressionsCount)
        .ThenBy(item => item.CampaignName)
        .ToList();
    }

    public async Task<RevenueEstimateDataDto> GetRevenueEstimateDataAsync(
        int merchantId,
        DateTime fromUtc,
        DateTime toUtc,
        CancellationToken cancellationToken)
    {
        var vndClicks = from click in dbContext.CampaignClicks.AsNoTracking()
                        join campaign in dbContext.Campaigns.AsNoTracking() on click.CampaignId equals campaign.Id
                        join product in dbContext.Products.AsNoTracking() on click.ProductId equals (int?)product.Id
                        where campaign.MerchantId == merchantId
                              && product.MerchantId == merchantId
                              && product.Currency == "VND"
                              && click.OccurredAt >= fromUtc && click.OccurredAt < toUtc
                        select product.Price;

        var eligibleClicks = await vndClicks.LongCountAsync(cancellationToken);
        var averagePrice = eligibleClicks == 0
            ? (decimal?)null
            : await vndClicks.AverageAsync(cancellationToken);

        return new RevenueEstimateDataDto
        {
            EligibleClicksCount = eligibleClicks,
            AverageProductPriceVnd = averagePrice
        };
    }

    private static string? GetStorePlatform(string externalUrl)
    {
        if (!Uri.TryCreate(externalUrl, UriKind.Absolute, out var uri)) return null;
        if (uri.Host.Contains("shopee", StringComparison.OrdinalIgnoreCase)) return "Shopee";
        if (uri.Host.Contains("lazada", StringComparison.OrdinalIgnoreCase)) return "Lazada";
        return null;
    }
}
