using System.Text.Json;
using FashionAI.Core.Catalog;
using FashionAI.Core.Entities;
using FashionAI.Infrastructure.Data;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Catalog;

public sealed class CatalogProductService(AppDbContext db) : ICatalogProductService
{
    private IQueryable<Product> CatalogProducts => db.Products
        .Include(product => product.Category)
        .Include(product => product.Style);

    public async Task<IReadOnlyList<CatalogProductResponse>> ListAsync(CancellationToken ct)
    {
        var products = await CatalogProducts.AsNoTracking()
            .OrderByDescending(product => product.Id)
            .ToListAsync(ct);
        var images = await LoadImagesAsync(products.Select(product => product.Id), ct);
        return products.Select(product => Map(product, images.GetValueOrDefault(product.Id))).ToArray();
    }

    public async Task<IReadOnlyList<CatalogProductResponse>> ListByMerchantAsync(int userId, CancellationToken ct)
    {
        var merchantId = await GetMerchantIdAsync(userId, ct);
        var products = await CatalogProducts.AsNoTracking()
            .Where(product => product.MerchantId == merchantId)
            .OrderByDescending(product => product.UpdatedAt)
            .ThenByDescending(product => product.Id)
            .ToListAsync(ct);
        var images = await LoadImagesAsync(products.Select(product => product.Id), ct);
        return products.Select(product => Map(product, images.GetValueOrDefault(product.Id))).ToArray();
    }

    public async Task<CatalogProductResponse> GetAsync(int id, CancellationToken ct)
    {
        var product = await CatalogProducts.AsNoTracking()
            .SingleOrDefaultAsync(product => product.Id == id, ct)
            ?? throw new CatalogException(404, "Không tìm thấy sản phẩm.");
        var images = await LoadImagesAsync([product.Id], ct);
        return Map(product, images.GetValueOrDefault(product.Id));
    }

    public async Task<CatalogProductResponse> SaveAsync(int? id, int userId, SaveCatalogProductRequest request, CancellationToken ct)
    {
        var merchantId = await GetMerchantIdAsync(userId, ct);
        var product = id.HasValue
            ? await CatalogProducts.SingleOrDefaultAsync(item => item.Id == id.Value && item.MerchantId == merchantId, ct)
                ?? throw new CatalogException(404, "Không tìm thấy sản phẩm thuộc gian hàng của bạn.")
            : new Product { MerchantId = merchantId, CreatedAt = DateTime.UtcNow };

        var sku = request.Sku.Trim();
        var slug = string.IsNullOrWhiteSpace(request.Slug) ? product.Slug : request.Slug.Trim();
        if (string.IsNullOrWhiteSpace(slug)) slug = $"fashion-{Guid.NewGuid():N}";
        if (request.Tags.Any(tag => string.IsNullOrWhiteSpace(tag) || tag.Length > 50))
            throw new CatalogException(400, "Mỗi tag phải có từ 1 đến 50 ký tự.");
        if (string.IsNullOrWhiteSpace(sku) || string.IsNullOrWhiteSpace(request.Marketplace) ||
            string.IsNullOrWhiteSpace(request.Description))
            throw new CatalogException(400, "Vui lòng điền đầy đủ thông tin sản phẩm.");
        if (!request.ImageUsageConfirmed)
            throw new CatalogException(400, "Bạn cần xác nhận quyền sử dụng hình ảnh.");
        if (!Uri.TryCreate(request.StoreUrl, UriKind.Absolute, out var storeUrl) ||
            storeUrl.Scheme is not ("http" or "https"))
            throw new CatalogException(400, "URL cửa hàng phải bắt đầu bằng http:// hoặc https://.");
        if (await db.Products.AnyAsync(item => item.Sku == sku && item.Id != (id ?? 0), ct))
            throw new CatalogException(409, "Mã SKU đã được sử dụng.");
        if (await db.Products.AnyAsync(item => item.Slug == slug && item.Id != (id ?? 0), ct))
            throw new CatalogException(409, "Slug sản phẩm đã tồn tại.");

        var category = await db.ProductCategories.FindAsync([request.CategoryId], ct)
            ?? throw new CatalogException(400, "Danh mục không tồn tại.");
        if (!category.IsActive && product.CategoryId != category.Id)
            throw new CatalogException(400, "Danh mục đã ngừng hoạt động.");

        var image = CatalogImage.Normalize(request.ImageUrl);
        var active = request.Status == "Đang bán" && request.IsActive;
        var tags = request.Tags.Select(tag => tag.Trim()).Distinct(StringComparer.OrdinalIgnoreCase).ToArray();
        var styleTags = ReadValues(product.StyleTagsJson)
            .Where(value => !string.Equals(value, product.Style?.Name, StringComparison.OrdinalIgnoreCase))
            .Prepend(request.Style.Trim())
            .Where(value => !string.IsNullOrWhiteSpace(value))
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToArray();

        product.Name = request.Name.Trim();
        product.Slug = slug;
        product.Sku = sku;
        product.Brand = sku;
        product.Description = request.Description.Trim();
        product.Price = request.Price;
        product.Stock = request.Stock ?? product.Stock;
        product.CategoryId = category.Id;
        product.Category = category;
        product.ExternalUrl = request.StoreUrl.Trim();
        product.Marketplace = request.Marketplace.Trim();
        product.Color = request.Color;
        product.Status = active ? "active" : "inactive";
        product.IsAvailable = active;
        product.ImageUsageConfirmed = request.ImageUsageConfirmed;
        product.TagsJson = JsonSerializer.Serialize(tags);
        product.StyleTagsJson = JsonSerializer.Serialize(styleTags);
        var style = await db.Styles
            .FirstOrDefaultAsync(item => item.Name == request.Style.Trim() || item.Code == request.Style.Trim(), ct);
        product.StyleId = style?.Id;
        product.Style = style;

        if (!id.HasValue) db.Products.Add(product);
        var productImage = await db.ProductImages
            .SingleOrDefaultAsync(item => item.ProductId == product.Id && item.SortOrder == 0, ct);
        if (productImage is null)
        {
            productImage = new ProductImage { Product = product, SortOrder = 0, ImageUrl = image };
            db.ProductImages.Add(productImage);
        }
        else
        {
            productImage.ImageUrl = image;
        }

        try
        {
            await db.SaveChangesAsync(ct);
        }
        catch (DbUpdateException ex) when (ex.InnerException is SqlException { Number: 2601 or 2627 })
        {
            throw new CatalogException(409, "Slug hoặc mã SKU sản phẩm đã tồn tại.");
        }
        catch (DbUpdateException ex) when (ex.InnerException is SqlException { Number: 547 })
        {
            throw new CatalogException(409, "Dữ liệu đang được sử dụng hoặc danh mục không còn tồn tại.");
        }

        return Map(product, image);
    }

    public async Task DeleteAsync(int id, int userId, CancellationToken ct)
    {
        var merchantId = await GetMerchantIdAsync(userId, ct);
        var product = await CatalogProducts.SingleOrDefaultAsync(
            item => item.Id == id && item.MerchantId == merchantId, ct)
            ?? throw new CatalogException(404, "Không tìm thấy sản phẩm thuộc gian hàng của bạn.");
        var images = db.ProductImages.Where(image => image.ProductId == id);
        db.ProductImages.RemoveRange(images);
        db.Products.Remove(product);
        try
        {
            await db.SaveChangesAsync(ct);
        }
        catch (DbUpdateException ex) when (ex.InnerException is SqlException { Number: 547 })
        {
            throw new CatalogException(409, "Không thể xóa sản phẩm đang được sử dụng bởi chiến dịch hoặc nội dung khác.");
        }
    }

    public async Task<CatalogProductResponse> UpdateStockAsync(
        int id, int userId, StockUpdateRequest request, CancellationToken ct)
    {
        var merchantId = await GetMerchantIdAsync(userId, ct);
        var count = await db.Products
            .Where(product => product.Id == id && product.MerchantId == merchantId &&
                product.Stock == request.ExpectedStock)
            .ExecuteUpdateAsync(setters => setters.SetProperty(product => product.Stock, request.Stock), ct);
        if (count == 0)
        {
            if (!await db.Products.AnyAsync(product => product.Id == id &&
                    product.MerchantId == merchantId, ct))
                throw new CatalogException(404, "Không tìm thấy sản phẩm thuộc gian hàng của bạn.");
            throw new CatalogException(409, "Tồn kho đã được thay đổi ở phiên khác. Hãy tải lại dữ liệu.");
        }
        return await GetAsync(id, ct);
    }

    internal static CatalogProductResponse Map(Product product, string? imageUrl)
    {
        var style = product.Style?.Name ?? ReadValues(product.StyleTagsJson).FirstOrDefault() ?? "";
        var tags = ReadValues(product.TagsJson);
        var storeUrl = product.ExternalUrl;
        var marketplace = product.Marketplace ?? InferMarketplace(storeUrl);
        var isActive = product.Status == "active" && product.IsAvailable;
        var slug = product.Slug ?? $"product-{product.Id}";
        return new(
            product.Id,
            product.Name,
            slug,
            product.Description,
            product.Price,
            product.Stock,
            product.CategoryId,
            product.Category?.Name ?? "",
            imageUrl,
            isActive,
            product.Sku ?? product.Brand ?? "",
            style,
            marketplace,
            storeUrl,
            product.ImageUsageConfirmed,
            string.IsNullOrWhiteSpace(product.Color) ? "#e9e4de" : product.Color,
            isActive ? "Đang bán" : "Tạm ẩn",
            tags,
            CatalogSamples.IsSample(slug, storeUrl));
    }

    private async Task<int> GetMerchantIdAsync(int userId, CancellationToken ct) =>
        await db.Merchants.AsNoTracking()
            .Where(merchant => merchant.OwnerUserId == userId)
            .Select(merchant => (int?)merchant.Id)
            .FirstOrDefaultAsync(ct)
        ?? throw new CatalogException(403, "Tài khoản hiện tại chưa được liên kết với gian hàng Merchant.");

    private async Task<Dictionary<int, string>> LoadImagesAsync(IEnumerable<int> productIds, CancellationToken ct)
    {
        var ids = productIds.ToArray();
        if (ids.Length == 0) return [];
        var rows = await db.ProductImages.AsNoTracking()
            .Where(image => ids.Contains(image.ProductId))
            .OrderBy(image => image.SortOrder)
            .ThenBy(image => image.Id)
            .Select(image => new { image.ProductId, image.ImageUrl })
            .ToListAsync(ct);
        return rows.GroupBy(image => image.ProductId)
            .ToDictionary(group => group.Key, group => group.First().ImageUrl);
    }

    private static string[] ReadValues(string? json)
    {
        if (string.IsNullOrWhiteSpace(json)) return [];
        try
        {
            return JsonSerializer.Deserialize<string[]>(json)?
                .Where(value => !string.IsNullOrWhiteSpace(value)).ToArray() ?? [];
        }
        catch (JsonException)
        {
            return [];
        }
    }

    private static string InferMarketplace(string url)
    {
        if (!Uri.TryCreate(url, UriKind.Absolute, out var uri)) return "";
        if (uri.Host.EndsWith("shopee.vn", StringComparison.OrdinalIgnoreCase)) return "Shopee";
        if (uri.Host.EndsWith("lazada.vn", StringComparison.OrdinalIgnoreCase)) return "Lazada";
        return uri.Host;
    }
}
