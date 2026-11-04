namespace FashionAI.Core.Entities;

public class Product
{
    public int Id { get; set; }
    // Thêm 2 thuộc tính này vào class Product hiện tại:
    public int CategoryId { get; set; }
    public Category? Category { get; set; }
    public int MerchantId { get; set; }
    public string Name { get; set; } = string.Empty;
    public decimal Price { get; set; }
    public string ImageUrl { get; set; } = string.Empty;
    public string StoreUrl { get; set; } = string.Empty;
    public string StyleTag { get; set; } = string.Empty;
    public bool IsPublished { get; set; } = true;
    public bool IsBoosted { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public User Merchant { get; set; } = null!;
    public ICollection<ClickLog> ClickLogs { get; set; } = new List<ClickLog>();
}
