using FashionAI.Core.DTOs.Campaigns;

namespace FashionAI.Core.Interfaces;

public interface ICampaignService
{
    Task<CampaignCreationResult> CreateAsync(int userId, CreateCampaignRequest request, CancellationToken cancellationToken);
    Task<IReadOnlyList<CampaignResponse>> GetMerchantCampaignsAsync(int userId, CancellationToken cancellationToken);
    Task<CampaignResponse?> GetCampaignByIdAsync(int userId, int campaignId, CancellationToken cancellationToken);
}

