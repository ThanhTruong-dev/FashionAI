using System.Globalization;
using System.Text.Json;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Services;

public class RecommendationProductService(AppDbContext db) : IRecommendationProductService
{
    public async Task<RecommendationProductPage> GetPageAsync(
        int page,
        int pageSize,
        string source,
        string? marketplace,
        CancellationToken cancellationToken,
        string? search = null,
        int? categoryId = null,
        int? styleId = null,
        decimal? minPrice = null,
        decimal? maxPrice = null)
    {
        var normalizedSource = source?.Trim().ToLowerInvariant() ?? "all";
        var normalizedMarketplace = marketplace?.Trim().ToLowerInvariant();
        var normalizedSearch = string.IsNullOrWhiteSpace(search) ? null : search.Trim();

        // 1. IsAvailable is the existing stock signal; the schema has no stock quantity.
        // 2. Reject unsupported currency/status/invalid data instead of inventing data.
        // 3. Exclude Baby/Children items so recommendations only contain adult products.
        var internalQuery = db.Products.AsNoTracking().Where(p =>
            p.Status == "active" && p.IsAvailable &&
            p.Merchant != null && (p.Merchant.Status == "verified" || p.Merchant.Status == "active") &&
            p.Currency == "VND" && p.Price >= 0 && p.Name.Trim() != "" &&
            (p.Category == null || (
                !p.Category.Name.Contains("Baby") &&
                !p.Category.Name.Contains("Children") &&
                !p.Category.Name.Contains("Kids") &&
                !p.Category.Name.Contains("Toddler") &&
                !p.Category.Name.Contains("Infant") &&
                !p.Category.Name.Contains("Newborn") &&
                !p.Category.Name.Contains("Trẻ em") &&
                !p.Category.Name.Contains("Sơ sinh") &&
                !p.Category.Name.Contains("Bé trai") &&
                !p.Category.Name.Contains("Bé gái") &&
                !p.Category.Name.Contains("Cho bé")
            )) &&
            !p.Name.Contains("Baby/Children") &&
            !p.Name.Contains("trẻ em") &&
            !p.Name.Contains("sơ sinh") &&
            !p.Name.Contains("bé trai") &&
            !p.Name.Contains("bé gái") &&
            !p.Name.Contains("cho bé"));

        var externalQuery = db.ExternalProducts.AsNoTracking().Where(p =>
            p.Status == "active" && p.IsAvailable &&
            p.Currency == "VND" && p.Price >= 0 && p.Name.Trim() != "" &&
            (p.Source == "shopee" || p.Source == "lazada") && p.SourceProductCode.Trim() != "" &&
            (p.Category == null || (
                !p.Category.Name.Contains("Baby") &&
                !p.Category.Name.Contains("Children") &&
                !p.Category.Name.Contains("Kids") &&
                !p.Category.Name.Contains("Toddler") &&
                !p.Category.Name.Contains("Infant") &&
                !p.Category.Name.Contains("Newborn") &&
                !p.Category.Name.Contains("Trẻ em") &&
                !p.Category.Name.Contains("Sơ sinh") &&
                !p.Category.Name.Contains("Bé trai") &&
                !p.Category.Name.Contains("Bé gái") &&
                !p.Category.Name.Contains("Cho bé")
            )) &&
            !p.Name.Contains("Baby/Children") &&
            !p.Name.Contains("trẻ em") &&
            !p.Name.Contains("sơ sinh") &&
            !p.Name.Contains("bé trai") &&
            !p.Name.Contains("bé gái") &&
            !p.Name.Contains("cho bé"));

        if (!string.IsNullOrEmpty(normalizedMarketplace))
        {
            externalQuery = externalQuery.Where(p => p.Source == normalizedMarketplace);
        }

        // Strict price filtering for all SQL Server Database products (internal & external)
        if (minPrice.HasValue)
        {
            internalQuery = internalQuery.Where(p => p.Price >= minPrice.Value);
            externalQuery = externalQuery.Where(p => p.Price >= minPrice.Value);
        }

        if (maxPrice.HasValue)
        {
            internalQuery = internalQuery.Where(p => p.Price <= maxPrice.Value);
            externalQuery = externalQuery.Where(p => p.Price <= maxPrice.Value);
        }

        if (categoryId.HasValue)
        {
            internalQuery = internalQuery.Where(p => p.CategoryId == categoryId.Value);
            externalQuery = externalQuery.Where(p => p.CategoryId == categoryId.Value);
        }

        if (styleId.HasValue)
        {
            internalQuery = internalQuery.Where(p => p.StyleId == styleId.Value);
            externalQuery = externalQuery.Where(p => p.StyleId == styleId.Value);
        }

        if (!string.IsNullOrEmpty(normalizedSearch))
        {
            internalQuery = internalQuery.Where(p =>
                p.Name.Contains(normalizedSearch) ||
                (p.Description != null && p.Description.Contains(normalizedSearch)) ||
                (p.GarmentType != null && p.GarmentType.Contains(normalizedSearch)) ||
                (p.Category != null && p.Category.Name.Contains(normalizedSearch)));

            externalQuery = externalQuery.Where(p =>
                p.Name.Contains(normalizedSearch) ||
                (p.Description != null && p.Description.Contains(normalizedSearch)) ||
                (p.GarmentType != null && p.GarmentType.Contains(normalizedSearch)) ||
                (p.Category != null && p.Category.Name.Contains(normalizedSearch)));
        }

        // Determine candidate keys based on requested source
        IQueryable<KeyRow> keys;
        if (normalizedSource == "sql_server")
        {
            keys = internalQuery.Select(p => new KeyRow { SourceRank = 0, Id = p.Id });
        }
        else if (normalizedSource == "external" || !string.IsNullOrEmpty(normalizedMarketplace))
        {
            keys = externalQuery.Select(p => new KeyRow { SourceRank = 1, Id = p.Id });
        }
        else
        {
            var internalKeys = internalQuery.Select(p => new KeyRow { SourceRank = 0, Id = p.Id });
            var externalKeys = externalQuery.Select(p => new KeyRow { SourceRank = 1, Id = p.Id });
            keys = internalKeys.Concat(externalKeys);
        }

        var total = await keys.LongCountAsync(cancellationToken);
        var offset = checked((page - 1) * pageSize);
        var pageKeys = await keys.OrderBy(p => p.SourceRank).ThenBy(p => p.Id)
            .Skip(offset).Take(pageSize).ToListAsync(cancellationToken);

        var internalIds = pageKeys.Where(p => p.SourceRank == 0).Select(p => p.Id).ToArray();
        var externalIds = pageKeys.Where(p => p.SourceRank == 1).Select(p => p.Id).ToArray();
        var rows = new List<CatalogRow>(pageKeys.Count);

        if (internalIds.Length > 0)
        {
            rows.AddRange(await db.Products.AsNoTracking()
                .Where(p => internalIds.Contains(p.Id))
                .Select(p => new CatalogRow
                {
                    Id = p.Id,
                    SourceRank = 0,
                    Name = p.Name,
                    Category = p.Category == null ? null : p.Category.Name,
                    Price = p.Price,
                    MerchantId = p.MerchantId,
                    ProductUrl = p.ExternalUrl,
                    ImageUrl = db.ProductImages.Where(i => i.ProductId == p.Id)
                        .OrderBy(i => i.SortOrder).ThenBy(i => i.Id).Select(i => i.ImageUrl).FirstOrDefault(),
                    GarmentType = p.GarmentType,
                    Color = p.Color,
                    Pattern = p.Pattern,
                    Description = p.Description,
                    StyleTagsJson = p.StyleTagsJson,
                    StyleName = p.Style == null ? null : p.Style.Name,
                    OccasionsJson = p.OccasionsJson,
                    UpdatedAt = p.UpdatedAt
                }).ToListAsync(cancellationToken));
        }

        if (externalIds.Length > 0)
        {
            rows.AddRange(await db.ExternalProducts.AsNoTracking()
                .Where(p => externalIds.Contains(p.Id))
                .Select(p => new CatalogRow
                {
                    Id = p.Id,
                    SourceRank = 1,
                    SourceProductCode = p.SourceProductCode,
                    Marketplace = p.Source,
                    Name = p.Name,
                    Category = p.Category == null ? null : p.Category.Name,
                    Price = p.Price,
                    ProductUrl = p.ProductUrl,
                    ImageUrl = p.ImageUrl,
                    GarmentType = p.GarmentType,
                    Color = p.Color,
                    Pattern = p.Pattern,
                    Description = p.Description,
                    StyleTagsJson = p.StyleTagsJson,
                    StyleName = p.Style == null ? null : p.Style.Name,
                    OccasionsJson = p.OccasionsJson,
                    UpdatedAt = p.UpdatedAt
                }).ToListAsync(cancellationToken));
        }

        var products = rows.OrderBy(p => p.SourceRank).ThenBy(p => p.Id).Select(Map).ToArray();
        return new(products, page, pageSize, total, (long)offset + pageSize < total);
    }

    public async Task<IReadOnlyList<RecommendationProduct>> GetCandidateProductsAsync(
        int limit = 1000,
        string source = "all",
        string? marketplace = null,
        CancellationToken cancellationToken = default,
        decimal? minPrice = null,
        decimal? maxPrice = null)
    {
        var clampedLimit = Math.Clamp(limit, 1, RecommendationCatalogLimits.MaxPageSize);
        var page = await GetPageAsync(1, clampedLimit, source, marketplace, cancellationToken, minPrice: minPrice, maxPrice: maxPrice);
        return page.Products.Where(p => !string.IsNullOrWhiteSpace(p.ImageUrl)).ToArray();
    }

    private static RecommendationProduct Map(CatalogRow row)
    {
        var isInternal = row.SourceRank == 0;
        var rawId = isInternal ? row.Id.ToString(CultureInfo.InvariantCulture) : (row.SourceProductCode?.Trim() ?? "");
        var productId = string.IsNullOrWhiteSpace(rawId) ? row.Id.ToString(CultureInfo.InvariantCulture) : Truncate(rawId, 200);
        var source = isInternal ? "sql_server" : "external";
        var marketplace = isInternal ? null : Text(row.Marketplace?.ToLowerInvariant());
        var rawName = row.Name?.Trim() ?? "";
        var name = string.IsNullOrWhiteSpace(rawName) ? "Product" : Truncate(rawName, 200);
        var category = Text(row.Category);

        var garmentType = Text(row.GarmentType) ?? category;
        var color = Text(row.Color);
        var pattern = Text(row.Pattern);
        var description = Truncate(row.Description?.Trim() ?? "", 4000);
        var styles = Values(row.StyleTagsJson, row.StyleName);
        var occasions = Values(row.OccasionsJson);

        var attributes = new ProductAttributes(garmentType, color, pattern, description, styles, occasions);

        var imageUrl = VerifiedImageUrl(row.ImageUrl);
        var productUrl = HttpUrl(row.ProductUrl);
        var merchantId = row.MerchantId.HasValue ? row.MerchantId.Value.ToString(CultureInfo.InvariantCulture) : null;
        var updatedAt = DateTime.SpecifyKind(row.UpdatedAt == default ? DateTime.UtcNow : row.UpdatedAt, DateTimeKind.Utc)
            .ToString("yyyy-MM-ddTHH:mm:ssZ", CultureInfo.InvariantCulture);

        return new(
            ProductId: productId,
            Source: source,
            Marketplace: marketplace,
            Name: name,
            Category: category,
            Attributes: attributes,
            Price: row.Price,
            Currency: "VND",
            ImageUrl: imageUrl,
            ProductUrl: productUrl,
            Availability: "available",
            MerchantId: merchantId,
            UpdatedAt: updatedAt);
    }

    private static string? Text(string? value)
    {
        if (string.IsNullOrWhiteSpace(value)) return null;
        var trimmed = value.Trim();
        return trimmed.Length <= 200 ? trimmed : trimmed[..200];
    }

    private static string Truncate(string value, int maxLength) =>
        value.Length <= maxLength ? value : value[..maxLength];

    private static string? HttpUrl(string? value)
    {
        if (string.IsNullOrWhiteSpace(value)) return null;
        var trimmed = value.Trim();
        if (trimmed.StartsWith("/uploads/", StringComparison.OrdinalIgnoreCase))
        {
            var publicBase = (Environment.GetEnvironmentVariable("BACKEND_PUBLIC_BASE_URL") ?? "http://localhost:5000").TrimEnd('/');
            trimmed = $"{publicBase}{trimmed}";
        }
        var text = Truncate(trimmed, 2048);
        return Uri.TryCreate(text, UriKind.Absolute, out var uri) &&
            uri.Scheme is "http" or "https" && !string.IsNullOrEmpty(uri.Host) ? text : null;
    }

    private static string? VerifiedImageUrl(string? value)
    {
        var text = HttpUrl(value);
        if (text is null || !Uri.TryCreate(text, UriKind.Absolute, out var uri))
            return null;

        var host = uri.Host.ToLowerInvariant();
        if (host is "example.com" or "example.org" or "example.net"
                or "placeholder.com" or "via.placeholder.com" or "dummyimage.com"
                or "placehold.co" or "fakeimg.pl" ||
            host.EndsWith(".example.com", StringComparison.Ordinal) ||
            host.EndsWith(".example.org", StringComparison.Ordinal) ||
            host.EndsWith(".example.net", StringComparison.Ordinal) ||
            host.EndsWith(".example", StringComparison.Ordinal) ||
            host.EndsWith(".invalid", StringComparison.Ordinal) ||
            host.EndsWith(".test", StringComparison.Ordinal) ||
            host.EndsWith(".placeholder.com", StringComparison.Ordinal) ||
            host.EndsWith(".dummyimage.com", StringComparison.Ordinal) ||
            host.EndsWith(".placehold.co", StringComparison.Ordinal) ||
            host.EndsWith(".fakeimg.pl", StringComparison.Ordinal))
        {
            return null;
        }

        return text;
    }

    private static IReadOnlyList<string> Values(string? json, string? additional = null)
    {
        var values = new List<string>();
        if (!string.IsNullOrWhiteSpace(json))
        {
            try
            {
                using var document = JsonDocument.Parse(json);
                if (document.RootElement.ValueKind == JsonValueKind.Array)
                {
                    foreach (var item in document.RootElement.EnumerateArray())
                    {
                        if (item.ValueKind == JsonValueKind.String && Text(item.GetString()) is { } value)
                            values.Add(value);
                        if (values.Count == 50) break;
                    }
                }
            }
            catch (JsonException) { /* Malformed JSON attributes must not break catalog reading. */ }
        }
        if (Text(additional) is { } extra) values.Add(extra);
        return values.Distinct(StringComparer.OrdinalIgnoreCase).Take(50).ToArray();
    }

    private sealed class KeyRow
    {
        public int SourceRank { get; init; }
        public int Id { get; init; }
    }

    private sealed class CatalogRow
    {
        public int Id { get; init; }
        public int SourceRank { get; init; }
        public string? SourceProductCode { get; init; }
        public string? Marketplace { get; init; }
        public string Name { get; init; } = "";
        public string? Category { get; init; }
        public decimal Price { get; init; }
        public int? MerchantId { get; init; }
        public string? ImageUrl { get; init; }
        public string? ProductUrl { get; init; }
        public string? GarmentType { get; init; }
        public string? Color { get; init; }
        public string? Pattern { get; init; }
        public string? Description { get; init; }
        public string StyleTagsJson { get; init; } = "[]";
        public string? StyleName { get; init; }
        public string OccasionsJson { get; init; } = "[]";
        public DateTime UpdatedAt { get; init; }
    }
}
