namespace FashionAI.Core.Entities;

public class Merchant
{
    public int Id { get; set; }
    public int OwnerUserId { get; set; }
    public string ShopName { get; set; } = "";
    public string? Description { get; set; }
    public string Status { get; set; } = "pending";

    public User OwnerUser { get; set; } = null!;
}
