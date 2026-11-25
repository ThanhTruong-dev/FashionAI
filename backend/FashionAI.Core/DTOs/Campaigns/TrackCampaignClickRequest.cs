using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs.Campaigns;

public sealed class TrackCampaignClickRequest
{
    [Range(1, int.MaxValue)]
    public int? CampaignId { get; init; }

    [Range(1, int.MaxValue)]
    public int ProductId { get; init; }
}

public sealed record TrackCampaignClickResponse(int CampaignId, int ProductId, decimal ClickCost, decimal SpentBudget, decimal MaxBudget, string Status);

public sealed class TrackCampaignImpressionRequest
{
    [Range(1, int.MaxValue)]
    public int? CampaignId { get; init; }

    [Range(1, int.MaxValue)]
    public int ProductId { get; init; }
}

public sealed record TrackCampaignImpressionResponse(int CampaignId, int ProductId);
