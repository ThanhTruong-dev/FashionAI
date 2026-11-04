using FashionAI.Core.DTOs.Campaigns;

namespace FashionAI.Core.Interfaces;

public interface ICampaignService
{
    Task<CampaignCreationResult> CreateAsync(int userId, CreateCampaignRequest request, CancellationToken cancellationToken);
}
