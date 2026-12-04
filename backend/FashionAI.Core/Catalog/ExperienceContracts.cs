using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.Catalog;

public class StockUpdateRequest
{
    [Range(0, int.MaxValue)] public int Stock { get; set; }
    [Range(0, int.MaxValue)] public int ExpectedStock { get; set; }
}
public class StoreSettingsRequest
{
    [Required, StringLength(150)] public string StoreName { get; set; } = "";
    [Range(0, 1000000)] public int LowStockThreshold { get; set; } = 5;
    [Range(1, 20)] public int RecommendationLimit { get; set; } = 6;
    [Range(0, int.MaxValue)] public int Revision { get; set; }
}
public record StoreSettingsResponse(string StoreName, int LowStockThreshold, int RecommendationLimit, int Revision);
public record SuggestedProduct(CatalogProductResponse Product, double Score, string Reason);
public record SuggestionsResponse(string Source, string[] Tags, IReadOnlyList<SuggestedProduct> Products);
public class LookPinRequest
{
    [Range(1, int.MaxValue)] public int ProductId { get; set; }
    [Range(typeof(decimal), "0", "1")] public decimal X { get; set; }
    [Range(typeof(decimal), "0", "1")] public decimal Y { get; set; }
}
public class SaveLookRequest
{
    [Required, StringLength(150)] public string Title { get; set; } = "";
    [StringLength(2000)] public string Caption { get; set; } = "";
    [Required, StringLength(2800000)] public string ImageUrl { get; set; } = "";
    [Required, MinLength(1), MaxLength(20)] public LookPinRequest[] Pins { get; set; } = [];
}
public record LookPinResponse(int ProductId, decimal X, decimal Y, CatalogProductResponse Product);
public record LookResponse(int Id, string Title, string Caption, string ImageUrl, string StoreName,
    DateTime CreatedAt, IReadOnlyList<LookPinResponse> Pins);
public record CatalogShopResponse(int OwnerUserId, string StoreName, IReadOnlyList<CatalogProductResponse> Products,
    IReadOnlyList<LookResponse> Looks, bool HasMoreLooks);
public interface ICatalogExperienceService
{
    Task<IReadOnlyList<CatalogProductResponse>> DiscoverAsync(string? query, string? tag, CancellationToken ct);
    Task<SuggestionsResponse> SuggestAsync(string? query, string? color, int? productId, CancellationToken ct);
    Task<StoreSettingsResponse> SettingsAsync(int? ownerId, CancellationToken ct);
    Task<StoreSettingsResponse> SaveSettingsAsync(int? ownerId, StoreSettingsRequest request, CancellationToken ct);
    Task<IReadOnlyList<LookResponse>> LooksAsync(CancellationToken ct);
    Task<CatalogShopResponse> ShopAsync(int ownerUserId, int page, bool isOwner, CancellationToken ct);
    Task<LookResponse> SaveLookAsync(int? id, string authorId, bool isAdmin, SaveLookRequest request, CancellationToken ct);
    Task DeleteLookAsync(int id, string authorId, bool isAdmin, CancellationToken ct);
}
