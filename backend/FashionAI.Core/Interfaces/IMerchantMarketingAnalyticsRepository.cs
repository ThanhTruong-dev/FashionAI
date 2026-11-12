using FashionAI.Core.DTOs.Analytics;

namespace FashionAI.Core.Interfaces;

public interface IMerchantMarketingAnalyticsRepository
{
    Task<int?> FindMerchantIdByOwnerAsync(int userId, CancellationToken cancellationToken);
    Task<List<MarketingDailyAggregate>> GetDailyAggregatesAsync(int merchantId, DateTime fromUtc, DateTime toUtc, CancellationToken cancellationToken);
    Task<List<ProductMarketingRowDto>> GetProductRowsAsync(int merchantId, DateTime fromUtc, DateTime toUtc, CancellationToken cancellationToken);
    Task<List<CampaignMarketingRowDto>> GetCampaignRowsAsync(int merchantId, DateTime fromUtc, DateTime toUtc, CancellationToken cancellationToken);
    Task<RevenueEstimateDataDto> GetRevenueEstimateDataAsync(int merchantId, DateTime fromUtc, DateTime toUtc, CancellationToken cancellationToken);
}
