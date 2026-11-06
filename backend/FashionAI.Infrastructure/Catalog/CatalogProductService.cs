using FashionAI.Core.Catalog;
using FashionAI.Core.Entities;
using FashionAI.Infrastructure.Data;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using System.Text.Json;

namespace FashionAI.Infrastructure.Catalog;

public class CatalogProductService(CatalogDbContext db) : ICatalogProductService
{
    internal static CatalogProductResponse Map(CatalogProduct p) => new(p.Id, p.Name, p.Slug,
        p.Description, p.Price, p.Stock ?? 0, p.CategoryId, p.Category.Name,
        p.FashionDetails!.ImageDataUrl ?? p.ImageUrl, p.IsActive ?? false,
        p.FashionDetails.Sku, p.FashionDetails.Style, p.FashionDetails.Marketplace,
        p.FashionDetails.StoreUrl, p.FashionDetails.ImageUsageConfirmed, p.FashionDetails.Color,
        p.IsActive == true ? "Đang bán" : "Tạm ẩn", JsonSerializer.Deserialize<string[]>(p.FashionDetails.TagsJson) ?? [],
        CatalogSamples.IsSample(p.Slug, p.FashionDetails.StoreUrl));

    private IQueryable<CatalogProduct> FashionProducts => db.Products
        .Where(p => p.FashionDetails != null).Include(p => p.Category).Include(p => p.FashionDetails);

    public async Task<IReadOnlyList<CatalogProductResponse>> ListAsync(CancellationToken ct) =>
        (await FashionProducts.AsNoTracking().OrderByDescending(p => p.Id).ToListAsync(ct))
        .Select(Map).ToList();

    public async Task<CatalogProductResponse> GetAsync(int id, CancellationToken ct) =>
        Map(await FashionProducts.AsNoTracking().SingleOrDefaultAsync(p => p.Id == id, ct)
            ?? throw new CatalogException(404, "Không tìm thấy sản phẩm."));

    public async Task<CatalogProductResponse> SaveAsync(int? id, SaveCatalogProductRequest request, CancellationToken ct)
    {
        var product = id.HasValue
            ? await FashionProducts.SingleOrDefaultAsync(p => p.Id == id.Value, ct) ?? throw new CatalogException(404, "Không tìm thấy sản phẩm.")
            : new CatalogProduct { CreatedAt = DateTime.UtcNow, FashionDetails = new FashionProductDetails() };
        var sku = request.Sku.Trim();
        if (request.Tags.Any(t => string.IsNullOrWhiteSpace(t) || t.Length > 50))
            throw new CatalogException(400, "Mỗi tag phải có từ 1 đến 50 ký tự.");
        if (await db.FashionProductDetails.AnyAsync(p => p.Sku == sku && p.ProductId != (id ?? 0), ct))
            throw new CatalogException(409, "Mã SKU đã được sử dụng.");
        if (string.IsNullOrWhiteSpace(sku) || string.IsNullOrWhiteSpace(request.Style) ||
            string.IsNullOrWhiteSpace(request.Marketplace) || string.IsNullOrWhiteSpace(request.Description))
            throw new CatalogException(400, "Vui lòng điền đầy đủ thông tin sản phẩm.");
        if (!request.ImageUsageConfirmed)
            throw new CatalogException(400, "Bạn cần xác nhận quyền sử dụng hình ảnh.");
        if (!Uri.TryCreate(request.StoreUrl, UriKind.Absolute, out var store) || store.Scheme is not ("http" or "https"))
            throw new CatalogException(400, "URL cửa hàng phải bắt đầu bằng http:// hoặc https://.");
        var category = await db.Categories.FindAsync([request.CategoryId], ct)
            ?? throw new CatalogException(400, "Danh mục không tồn tại.");
        if (category.IsActive != true && product.CategoryId != category.Id)
            throw new CatalogException(400, "Danh mục đã ngừng hoạt động.");
        var slug = string.IsNullOrWhiteSpace(request.Slug) ? product.Slug : request.Slug;
        if (string.IsNullOrWhiteSpace(slug)) slug = "fashion-" + Guid.NewGuid().ToString("N");
        if (await db.Products.AnyAsync(p => p.Slug == slug && p.Id != (id ?? 0), ct))
            throw new CatalogException(409, "Slug sản phẩm đã tồn tại.");
        var imageUrl = CatalogImage.Normalize(request.ImageUrl);
        var isImageData = imageUrl.StartsWith("data:", StringComparison.Ordinal);
        product.Name = request.Name.Trim();
        product.Slug = slug;
        product.Description = request.Description?.Trim();
        product.Price = request.Price;
        product.Stock = request.Stock ?? product.Stock ?? 0;
        product.Category = category;
        product.CategoryId = category.Id;
        product.ImageUrl = isImageData ? null : imageUrl;
        product.IsActive = request.Status == "Đang bán";
        product.FashionDetails!.Sku = sku;
        product.FashionDetails.Style = request.Style.Trim();
        product.FashionDetails.Marketplace = request.Marketplace.Trim();
        product.FashionDetails.StoreUrl = request.StoreUrl.Trim();
        product.FashionDetails.ImageUsageConfirmed = request.ImageUsageConfirmed;
        product.FashionDetails.Color = request.Color;
        product.FashionDetails.ImageDataUrl = isImageData ? imageUrl : null;
        product.FashionDetails.TagsJson = JsonSerializer.Serialize(request.Tags.Select(t => t.Trim()).Distinct(StringComparer.OrdinalIgnoreCase).ToArray());
        if (!id.HasValue) db.Products.Add(product);
        await SaveChangesAsync(ct);
        return Map(product);
    }

    public async Task DeleteAsync(int id, CancellationToken ct)
    {
        var product = await FashionProducts.SingleOrDefaultAsync(p => p.Id == id, ct)
            ?? throw new CatalogException(404, "Không tìm thấy sản phẩm.");
        db.Products.Remove(product);
        await SaveChangesAsync(ct);
    }

    private async Task SaveChangesAsync(CancellationToken ct)
    {
        try { await db.SaveChangesAsync(ct); }
        catch (DbUpdateException ex) when (ex.InnerException is SqlException { Number: 2601 or 2627 })
        { throw new CatalogException(409, "Slug hoặc mã SKU sản phẩm đã tồn tại."); }
        catch (DbUpdateException ex) when (ex.InnerException is SqlException { Number: 547 })
        { throw new CatalogException(409, "Dữ liệu đang được sử dụng hoặc danh mục không còn tồn tại."); }
    }
}
