namespace FashionAI.Core.Entities;

public class Campaign
{
    public int Id { get; set; }
    public int MerchantId { get; set; }
    public string Name { get; set; } = "";
    public DateTime StartAt { get; set; }
    public DateTime EndAt { get; set; }
    public string Status { get; set; } = "draft";

    public Merchant Merchant { get; set; } = null!;
}
