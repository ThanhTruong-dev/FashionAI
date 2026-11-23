namespace FashionAI.Core.DTOs.Merchant;

public sealed class MerchantProductDto
{
    public int Id { get; init; }
    public string Name { get; init; } = string.Empty;
    public string Sku { get; init; } = string.Empty;
    public decimal Price { get; init; }
    public string Category { get; init; } = string.Empty;
    public string GarmentType { get; init; } = string.Empty;
    public string Color { get; init; } = string.Empty;
    public string Pattern { get; init; } = string.Empty;
    public string Style { get; init; } = string.Empty;
    public string Occasion { get; init; } = string.Empty;
    public IReadOnlyList<string> Occasions { get; init; } = [];
    public string Marketplace { get; init; } = "FashionAI";
    public string StoreUrl { get; init; } = string.Empty;
    public string Description { get; init; } = string.Empty;
    public string ImageUrl { get; init; } = string.Empty;
    public string Status { get; init; } = "Đang bán";
    public bool IsAvailable { get; init; } = true;
    public DateTime CreatedAt { get; init; }
    public DateTime UpdatedAt { get; init; }
}

public sealed class CreateMerchantProductRequest
{
    public string Name { get; init; } = string.Empty;
    public string? Sku { get; init; }
    public decimal Price { get; init; }
    public string? Category { get; init; }
    public string? GarmentType { get; init; }
    public string? Color { get; init; }
    public string? Pattern { get; init; }
    public string? Style { get; init; }
    public string? Occasion { get; init; }
    public IReadOnlyList<string>? Occasions { get; init; }
    public string? Marketplace { get; init; }
    public string? StoreUrl { get; init; }
    public string? Description { get; init; }
    public string? ImageUrl { get; init; }
    public string? Status { get; init; }
}

public sealed class UpdateMerchantProductRequest
{
    public string Name { get; init; } = string.Empty;
    public string? Sku { get; init; }
    public decimal Price { get; init; }
    public string? Category { get; init; }
    public string? GarmentType { get; init; }
    public string? Color { get; init; }
    public string? Pattern { get; init; }
    public string? Style { get; init; }
    public string? Occasion { get; init; }
    public IReadOnlyList<string>? Occasions { get; init; }
    public string? Marketplace { get; init; }
    public string? StoreUrl { get; init; }
    public string? Description { get; init; }
    public string? ImageUrl { get; init; }
    public string? Status { get; init; }
}

public sealed class PagedMerchantProductsResponse
{
    public IReadOnlyList<MerchantProductDto> Items { get; init; } = [];
    public int Page { get; init; }
    public int PageSize { get; init; }
    public int TotalCount { get; init; }
    public int TotalPages => PageSize > 0 ? (int)Math.Ceiling((double)TotalCount / PageSize) : 0;
}

