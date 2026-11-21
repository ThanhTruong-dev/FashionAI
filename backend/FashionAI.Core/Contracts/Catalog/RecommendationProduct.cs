using System.Text.Json.Serialization;

namespace FashionAI.Core.Contracts.Catalog;

public static class RecommendationCatalogLimits
{
    public const int MaxPageSize = 2000;
}

// Explicit names keep the AI contract independent of the application's JSON defaults.
public sealed record RecommendationProduct(
    [property: JsonPropertyName("product_id")] string ProductId,
    [property: JsonPropertyName("source")] string Source,
    [property: JsonPropertyName("marketplace")] string? Marketplace,
    [property: JsonPropertyName("name")] string Name,
    [property: JsonPropertyName("category")] string? Category,
    [property: JsonPropertyName("attributes")] ProductAttributes Attributes,
    [property: JsonPropertyName("price")] decimal? Price,
    [property: JsonPropertyName("currency")] string Currency,
    [property: JsonPropertyName("image_url")] string? ImageUrl,
    [property: JsonPropertyName("product_url")] string? ProductUrl,
    [property: JsonPropertyName("availability")] string Availability,
    [property: JsonPropertyName("merchant_id")] string? MerchantId,
    [property: JsonPropertyName("updated_at")] string? UpdatedAt);

public sealed record ProductAttributes(
    [property: JsonPropertyName("product_type_name")] string? ProductTypeName,
    [property: JsonPropertyName("colour_group_name")] string? ColourGroupName,
    [property: JsonPropertyName("graphical_appearance_name")] string? GraphicalAppearanceName,
    [property: JsonPropertyName("detail_desc")] string DetailDesc,
    [property: JsonPropertyName("styles")] IReadOnlyList<string> Styles,
    [property: JsonPropertyName("occasions")] IReadOnlyList<string> Occasions,
    [property: JsonPropertyName("index_group_name")] string? IndexGroupName = null);

public sealed record RecommendationProductPage(
    [property: JsonPropertyName("products")] IReadOnlyList<RecommendationProduct> Products,
    [property: JsonPropertyName("page")] int Page,
    [property: JsonPropertyName("page_size")] int PageSize,
    [property: JsonPropertyName("total_count")] long TotalCount,
    [property: JsonPropertyName("has_more")] bool HasMore);
