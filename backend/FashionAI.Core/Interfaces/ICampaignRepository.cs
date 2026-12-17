using FashionAI.Core.DTOs.Campaigns;

namespace FashionAI.Core.Interfaces;

public interface ICampaignRepository
{
    Task<int> CompleteExpiredAsync(DateTime utcNow, CancellationToken cancellationToken);
    Task<int?> FindMerchantIdByOwnerAsync(int userId, CancellationToken cancellationToken);
    Task<int?> FindApprovedMerchantIdByOwnerAsync(int userId, CancellationToken cancellationToken);
    Task<bool> MerchantOwnsProductsAsync(int merchantId, IReadOnlyCollection<int> productIds, CancellationToken cancellationToken);
    Task<bool> StylesExistAsync(IReadOnlyCollection<int> styleIds, CancellationToken cancellationToken);
    Task<CampaignResponse?> CreateAsync(CreateCampaignRequest request, int merchantId, CancellationToken cancellationToken);
    Task<IReadOnlyList<CampaignResponse>> GetMerchantCampaignsAsync(int merchantId, CancellationToken cancellationToken);
    Task<CampaignResponse?> GetCampaignByIdAsync(int merchantId, int campaignId, CancellationToken cancellationToken);
    Task<TrackCampaignClickResponse?> TrackClickAsync(int? userId, TrackCampaignClickRequest request, CancellationToken cancellationToken);
    Task<TrackCampaignImpressionResponse?> TrackImpressionAsync(int? userId, TrackCampaignImpressionRequest request, CancellationToken cancellationToken);
}

