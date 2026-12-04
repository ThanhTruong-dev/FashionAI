using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.Catalog;

public record ApiResponse<T>(bool Success, string Message, T? Data, string[]? Errors = null);
public sealed class SaveCatalogProductRequest
{
    [Required, StringLength(200)] public string Name { get; set; } = "";
    [StringLength(200), RegularExpression("^[a-z0-9]+(?:-[a-z0-9]+)*$")]
    public string Slug { get; set; } = "";
    [StringLength(10000)] public string? Description { get; set; }
    [Range(typeof(decimal), "0.01", "9999999999999999.99")] public decimal Price { get; set; }
    [Range(0, int.MaxValue)] public int? Stock { get; set; }
    [Range(1, int.MaxValue)] public int CategoryId { get; set; }
    [Required, StringLength(2800000)] public string ImageUrl { get; set; } = "";
    [Required, StringLength(100)] public string Sku { get; set; } = "";
    [StringLength(120)] public string Style { get; set; } = "";
    [Required, StringLength(50)] public string Marketplace { get; set; } = "";
    [Required, StringLength(2048)] public string StoreUrl { get; set; } = "";
    public bool ImageUsageConfirmed { get; set; }
    [Required, RegularExpression("^#[a-fA-F0-9]{6}$")] public string Color { get; set; } = "#e9e4de";
    [Required, RegularExpression("^(Đang bán|Tạm ẩn)$")] public string Status { get; set; } = "Đang bán";
    public bool IsActive { get; set; } = true;
    [Required, MaxLength(20)] public string[] Tags { get; set; } = [];
}
public record CatalogProductResponse(int Id, string Name, string Slug, string? Description,
    decimal Price, int Stock, int CategoryId, string Category, string? ImageUrl, bool IsActive,
    string Sku, string Style, string Marketplace, string StoreUrl, bool ImageUsageConfirmed, string Color, string Status,
    string[] Tags, bool IsSample);
public class CatalogException(int statusCode, string message) : Exception(message)
{
    public int StatusCode { get; } = statusCode;
}
public interface ICatalogProductService
{
    Task<IReadOnlyList<CatalogProductResponse>> ListPublicByMerchantAsync(int merchantId, CancellationToken ct);
    Task<IReadOnlyList<CatalogProductResponse>> ListAsync(CancellationToken ct);
    Task<IReadOnlyList<CatalogProductResponse>> ListByMerchantAsync(int userId, CancellationToken ct);
    Task<CatalogProductResponse> GetAsync(int id, CancellationToken ct, int? viewerUserId = null);
    Task<CatalogProductResponse> SaveAsync(int? id, int userId, SaveCatalogProductRequest request, CancellationToken ct);
    Task DeleteAsync(int id, int userId, CancellationToken ct);
    Task<CatalogProductResponse> UpdateStockAsync(int id, int userId, StockUpdateRequest request, CancellationToken ct);
}
