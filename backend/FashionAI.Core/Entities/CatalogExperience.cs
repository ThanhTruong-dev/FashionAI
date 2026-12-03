namespace FashionAI.Core.Entities;

public class CatalogLook
{
    public int Id { get; set; }
    public string Title { get; set; } = "";
    public string Caption { get; set; } = "";
    public string ImageUrl { get; set; } = "";
    public string AuthorId { get; set; } = "";
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public ICollection<CatalogLookPin> Pins { get; set; } = [];
}
public class CatalogLookPin
{
    public int Id { get; set; }
    public int LookId { get; set; }
    public int ProductId { get; set; }
    public decimal X { get; set; }
    public decimal Y { get; set; }
    public CatalogLook Look { get; set; } = null!;
    public Product Product { get; set; } = null!;
}
public class CatalogStoreSettings
{
    public int Id { get; set; }
    public int? MerchantId { get; set; }
    public string StoreName { get; set; } = "Linen Studio";
    public int LowStockThreshold { get; set; } = 5;
    public int RecommendationLimit { get; set; } = 6;
    public int Revision { get; set; }
}
