namespace FashionAI.Core.Entities;

public class CampaignProduct
{
    public int CampaignId { get; set; }
    public int ProductId { get; set; }

    public Campaign Campaign { get; set; } = null!;
    public Product Product { get; set; } = null!;
}
