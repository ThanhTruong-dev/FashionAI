namespace FashionAI.Core.Entities;

public class CampaignClick
{
    public int Id { get; set; }
    public int CampaignId { get; set; }
    public int? ProductId { get; set; }
    public int? UserId { get; set; }
    public int? ImpressionId { get; set; }
    public DateTime OccurredAt { get; set; } = DateTime.UtcNow;

    public Campaign Campaign { get; set; } = null!;
    public Product? Product { get; set; }
    public User? User { get; set; }
    public CampaignImpression? Impression { get; set; }
}
