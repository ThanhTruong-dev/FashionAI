namespace FashionAI.Core.Entities;

// Existing EcommerceSellerStudio schema, independent of the 37-table FashionAI model.
public class CatalogProduct
{
    public int Id { get; set; }
    public string Name { get; set; } = "";
    public string Slug { get; set; } = "";
    public string? Description { get; set; }
    public decimal Price { get; set; }
    public int? Stock { get; set; }
    public int CategoryId { get; set; }
    public string? ImageUrl { get; set; }
    public bool? IsActive { get; set; }
    public DateTime? CreatedAt { get; set; }
    public CatalogCategory Category { get; set; } = null!;
    public FashionProductDetails? FashionDetails { get; set; }
}

public class FashionProductDetails
{
    public int ProductId { get; set; }
    public string Sku { get; set; } = "";
    public string Style { get; set; } = "";
    public string Marketplace { get; set; } = "";
    public string StoreUrl { get; set; } = "";
    public bool ImageUsageConfirmed { get; set; }
    public string Color { get; set; } = "#e9e4de";
    public string? ImageDataUrl { get; set; }
    public string TagsJson { get; set; } = "[]";
    public CatalogProduct Product { get; set; } = null!;
}

public class CatalogCategory
{
    public int Id { get; set; }
    public string Name { get; set; } = "";
    public string Slug { get; set; } = "";
    public string? Description { get; set; }
    public int? ParentCategoryId { get; set; }
    public bool? IsActive { get; set; }
    public DateTime? CreatedAt { get; set; }
    public CatalogCategory? ParentCategory { get; set; }
    public ICollection<CatalogCategory> SubCategories { get; set; } = [];
    public ICollection<CatalogProduct> Products { get; set; } = [];
}
