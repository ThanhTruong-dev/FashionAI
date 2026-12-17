namespace FashionAI.Core.DTOs.Campaigns;

public sealed record CampaignCreationResult(
    CampaignResponse? Campaign,
    string? Error,
    bool IsForbidden = false,
    bool IsConflict = false)
{
    public bool IsSuccess => Campaign is not null;
}
