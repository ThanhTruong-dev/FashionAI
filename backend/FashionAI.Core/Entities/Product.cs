namespace FashionAI.Core.Entities;

public class Product
{
    public int Id { get; set; }
    public int MerchantId { get; set; }
    public int CategoryId { get; set; }
    public string Name { get; set; } = "";
    public string? Slug { get; set; }
    public string? Sku { get; set; }
    public decimal Price { get; set; }
    public int Stock { get; set; }
    public string ExternalUrl { get; set; } = "";
    public string? Marketplace { get; set; }
    public string Status { get; set; } = "active";
    public string Currency { get; set; } = "VND";
    public string? Description { get; set; }
    public string? Brand { get; set; }
    public string? Gender { get; set; }
    public string? GarmentType { get; set; }
    public string? Color { get; set; }
    public string? Material { get; set; }
    public string? Pattern { get; set; }
    public string? Fit { get; set; }
    public int? StyleId { get; set; }
    public string SizesJson { get; set; } = "[]";
    public string StyleTagsJson { get; set; } = "[]";
    public string SuitableBodyShapesJson { get; set; } = "[]";
    public string OccasionsJson { get; set; } = "[]";
    public string SeasonsJson { get; set; } = "[]";
    public string TagsJson { get; set; } = "[]";
    public string? EmbeddingJson { get; set; }
    public string? EmbeddingModel { get; set; }
    public bool IsAvailable { get; set; } = true;
    public bool ImageUsageConfirmed { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    public Merchant Merchant { get; set; } = null!;
    public ProductCategory Category { get; set; } = null!;
    public Style? Style { get; set; }
}
