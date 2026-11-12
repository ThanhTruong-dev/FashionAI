namespace FashionAI.Core.Entities;

public class AiRecommendationItem
{
    public int Id { get; set; }
    public int RunId { get; set; }
    public int? ProductId { get; set; }
    public int? ExternalProductId { get; set; }
    public string? ExternalProductCode { get; set; }
    public int Rank { get; set; }
    public decimal Score { get; set; }
    public string? Reason { get; set; }
    public string? ProductSnapshotJson { get; set; }

    public AiRecommendationRun Run { get; set; } = null!;
    public Product? Product { get; set; }
    public ExternalProduct? ExternalProduct { get; set; }
}
