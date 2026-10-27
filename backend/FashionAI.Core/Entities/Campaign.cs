namespace FashionAI.Core.Entities;

public class Campaign
{
    public int Id { get; set; }
    public int MerchantId { get; set; }
    public string Title { get; set; } = string.Empty;
    public decimal Budget { get; set; }
    public string Status { get; set; } = "Running";
    public DateTime StartDate { get; set; }
    public DateTime EndDate { get; set; }

    public User Merchant { get; set; } = null!;
}
