namespace FashionAI.Core.DTOs.Campaigns;

public sealed class CampaignResponse
{
    public int CampaignId { get; init; }
    public int MerchantId { get; init; }
    public string CampaignName { get; init; } = string.Empty;
    public List<int> ProductIds { get; init; } = [];
    public string PlacementLocation { get; init; } = string.Empty;
    public DateTime StartAt { get; init; }
    public DateTime EndAt { get; init; }
    public decimal MaxBudget { get; init; }
    public string BoostTier { get; init; } = "Standard";
    public decimal SpentBudget { get; init; }
    public string ImageUrl { get; init; } = string.Empty;
    public string Caption { get; init; } = string.Empty;
    public List<int> StyleTagIds { get; init; } = [];
    public string Status { get; init; } = string.Empty;
    public string DisplayStatus { get; init; } = string.Empty;
    public int ImpressionsCount { get; init; }
    public int ClicksCount { get; init; }
    public double CTR { get; init; }
    public DateTime CreatedAt { get; init; }
}
