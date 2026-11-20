namespace FashionAI.Core.Entities;

public class Campaign
{
    public int Id { get; set; }
    public int MerchantId { get; set; }
    public string Name { get; set; } = "";
    public DateTime StartAt { get; set; }
    public DateTime EndAt { get; set; }
    public string Status { get; set; } = "draft";
    public string PlacementLocation { get; set; } = "";
    public decimal MaxBudget { get; set; }
    public string BoostTier { get; set; } = "Standard";
    public decimal SpentBudget { get; set; }
    public string ImageUrl { get; set; } = "";
    public string Caption { get; set; } = "";
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public Merchant Merchant { get; set; } = null!;
}
