using FashionAI.Core.DTOs.Merchant;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Services;

public sealed class MerchantProductService(AppDbContext dbContext) : IMerchantProductService
{
    private async Task<int> GetMerchantIdOrThrowAsync(int userId, CancellationToken cancellationToken)
    {
        var merchant = await dbContext.Merchants.AsNoTracking()
            .FirstOrDefaultAsync(m => m.OwnerUserId == userId, cancellationToken);

        if (merchant is null)
        {
            throw new UnauthorizedAccessException("Tài khoản này chưa được liên kết với hồ sơ Merchant hợp lệ.");
        }

        return merchant.Id;
    }

    public async Task<PagedMerchantProductsResponse> GetProductsAsync(
        int userId,
        int page,
        int pageSize,
        string? search,
        string? status,
        string? style,
        CancellationToken cancellationToken)
    {
        var merchantId = await GetMerchantIdOrThrowAsync(userId, cancellationToken);
        if (page < 1) page = 1;
        if (pageSize is < 1 or > 100) pageSize = 10;

        var query = dbContext.Products
            .AsNoTracking()
            .Include(p => p.Category)
            .Include(p => p.Style)
            .Where(p => p.MerchantId == merchantId);

        if (!string.IsNullOrWhiteSpace(search))
        {
            var trimmedSearch = search.Trim();
            query = query.Where(p => p.Name.Contains(trimmedSearch) || (p.Brand != null && p.Brand.Contains(trimmedSearch)));
        }

        if (!string.IsNullOrWhiteSpace(status))
        {
            var trimmedStatus = status.Trim();
            if (trimmedStatus.Equals("Đang bán", StringComparison.OrdinalIgnoreCase) || trimmedStatus.Equals("active", StringComparison.OrdinalIgnoreCase))
            {
                query = query.Where(p => p.IsAvailable && p.Status == "active");
            }
            else if (trimmedStatus.Equals("Tạm ẩn", StringComparison.OrdinalIgnoreCase) || trimmedStatus.Equals("inactive", StringComparison.OrdinalIgnoreCase))
            {
                query = query.Where(p => !p.IsAvailable || p.Status != "active");
            }
        }

        if (!string.IsNullOrWhiteSpace(style))
        {
            var trimmedStyle = style.Trim();
            query = query.Where(p => p.Style != null && p.Style.Name == trimmedStyle);
        }

        var totalCount = await query.CountAsync(cancellationToken);

        var products = await query
            .OrderByDescending(p => p.UpdatedAt)
            .ThenByDescending(p => p.Id)
            .Skip((page - 1) * pageSize)
            .Take(pageSize)
            .ToListAsync(cancellationToken);

        var productIds = products.Select(p => p.Id).ToList();
        var images = await dbContext.ProductImages.AsNoTracking()
            .Where(img => productIds.Contains(img.ProductId))
            .OrderBy(img => img.SortOrder)
            .ToListAsync(cancellationToken);

        var imagesByProductId = images
            .GroupBy(img => img.ProductId)
            .ToDictionary(g => g.Key, g => g.First().ImageUrl);

        var items = products.Select(p => ToDto(p, imagesByProductId.GetValueOrDefault(p.Id, string.Empty))).ToList();

        return new PagedMerchantProductsResponse
        {
            Items = items,
            Page = page,
            PageSize = pageSize,
            TotalCount = totalCount
        };
    }

    public async Task<MerchantProductDto?> GetProductByIdAsync(int userId, int productId, CancellationToken cancellationToken)
    {
        var merchantId = await GetMerchantIdOrThrowAsync(userId, cancellationToken);

        var product = await dbContext.Products
            .AsNoTracking()
            .Include(p => p.Category)
            .Include(p => p.Style)
            .FirstOrDefaultAsync(p => p.Id == productId && p.MerchantId == merchantId, cancellationToken);

        if (product is null) return null;

        var imageUrl = await dbContext.ProductImages.AsNoTracking()
            .Where(img => img.ProductId == product.Id)
            .OrderBy(img => img.SortOrder)
            .Select(img => img.ImageUrl)
            .FirstOrDefaultAsync(cancellationToken) ?? string.Empty;

        return ToDto(product, imageUrl);
    }

    public async Task<MerchantProductDto> CreateProductAsync(
        int userId,
        CreateMerchantProductRequest request,
        CancellationToken cancellationToken)
    {
        var merchantId = await GetMerchantIdOrThrowAsync(userId, cancellationToken);

        if (string.IsNullOrWhiteSpace(request.Name))
            throw new ArgumentException("Tên sản phẩm không được để trống.");
        if (request.Price < 0)
            throw new ArgumentException("Giá sản phẩm phải lớn hơn hoặc bằng 0.");

        var categoryId = await ResolveCategoryIdAsync(request.Category, cancellationToken);
        var styleId = await ResolveStyleIdAsync(request.Style, cancellationToken);

        var isAvailable = !request.Status?.Equals("Tạm ẩn", StringComparison.OrdinalIgnoreCase) ?? true;
        var status = isAvailable ? "active" : "inactive";

        var product = new Product
        {
            MerchantId = merchantId,
            CategoryId = categoryId,
            StyleId = styleId,
            Name = request.Name.Trim(),
            Brand = !string.IsNullOrWhiteSpace(request.Sku) ? request.Sku.Trim() : null,
            Price = request.Price,
            ExternalUrl = request.StoreUrl?.Trim() ?? string.Empty,
            Description = request.Description?.Trim(),
            Status = status,
            IsAvailable = isAvailable,
            Currency = "VND",
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow
        };

        dbContext.Products.Add(product);
        await dbContext.SaveChangesAsync(cancellationToken);

        var imageUrl = request.ImageUrl?.Trim() ?? string.Empty;
        if (!string.IsNullOrEmpty(imageUrl))
        {
            dbContext.ProductImages.Add(new ProductImage
            {
                ProductId = product.Id,
                ImageUrl = imageUrl,
                SortOrder = 0
            });
            await dbContext.SaveChangesAsync(cancellationToken);
        }

        // Re-fetch category & style for DTO
        var created = await dbContext.Products
            .AsNoTracking()
            .Include(p => p.Category)
            .Include(p => p.Style)
            .FirstAsync(p => p.Id == product.Id, cancellationToken);

        return ToDto(created, imageUrl);
    }

    public async Task<MerchantProductDto?> UpdateProductAsync(
        int userId,
        int productId,
        UpdateMerchantProductRequest request,
        CancellationToken cancellationToken)
    {
        var merchantId = await GetMerchantIdOrThrowAsync(userId, cancellationToken);

        var product = await dbContext.Products
            .Include(p => p.Category)
            .Include(p => p.Style)
            .FirstOrDefaultAsync(p => p.Id == productId && p.MerchantId == merchantId, cancellationToken);

        if (product is null) return null;

        if (string.IsNullOrWhiteSpace(request.Name))
            throw new ArgumentException("Tên sản phẩm không được để trống.");
        if (request.Price < 0)
            throw new ArgumentException("Giá sản phẩm phải lớn hơn hoặc bằng 0.");

        var categoryId = await ResolveCategoryIdAsync(request.Category, cancellationToken);
        var styleId = await ResolveStyleIdAsync(request.Style, cancellationToken);

        var isAvailable = !request.Status?.Equals("Tạm ẩn", StringComparison.OrdinalIgnoreCase) ?? true;

        product.Name = request.Name.Trim();
        product.Price = request.Price;
        product.CategoryId = categoryId;
        product.StyleId = styleId;
        product.Brand = !string.IsNullOrWhiteSpace(request.Sku) ? request.Sku.Trim() : product.Brand;
        product.ExternalUrl = request.StoreUrl?.Trim() ?? product.ExternalUrl;
        product.Description = request.Description?.Trim();
        product.IsAvailable = isAvailable;
        product.Status = isAvailable ? "active" : "inactive";
        product.UpdatedAt = DateTime.UtcNow;

        if (!string.IsNullOrWhiteSpace(request.ImageUrl))
        {
            var existingImage = await dbContext.ProductImages
                .FirstOrDefaultAsync(img => img.ProductId == product.Id && img.SortOrder == 0, cancellationToken);

            if (existingImage is not null)
            {
                existingImage.ImageUrl = request.ImageUrl.Trim();
            }
            else
            {
                dbContext.ProductImages.Add(new ProductImage
                {
                    ProductId = product.Id,
                    ImageUrl = request.ImageUrl.Trim(),
                    SortOrder = 0
                });
            }
        }

        await dbContext.SaveChangesAsync(cancellationToken);

        var updatedImage = await dbContext.ProductImages.AsNoTracking()
            .Where(img => img.ProductId == product.Id)
            .OrderBy(img => img.SortOrder)
            .Select(img => img.ImageUrl)
            .FirstOrDefaultAsync(cancellationToken) ?? string.Empty;

        return ToDto(product, updatedImage);
    }

    public async Task<bool> DeleteProductAsync(int userId, int productId, CancellationToken cancellationToken)
    {
        var merchantId = await GetMerchantIdOrThrowAsync(userId, cancellationToken);

        var product = await dbContext.Products
            .FirstOrDefaultAsync(p => p.Id == productId && p.MerchantId == merchantId, cancellationToken);

        if (product is null) return false;

        // If product is linked in campaigns or orders, soft delete by setting IsAvailable = false and Status = "deleted"
        var hasCampaigns = await dbContext.CampaignProducts.AnyAsync(cp => cp.ProductId == productId, cancellationToken);
        var hasPostTags = await dbContext.PostProductTags.AnyAsync(pt => pt.ProductId == productId, cancellationToken);

        if (hasCampaigns || hasPostTags)
        {
            product.IsAvailable = false;
            product.Status = "deleted";
            product.UpdatedAt = DateTime.UtcNow;
        }
        else
        {
            var images = await dbContext.ProductImages.Where(img => img.ProductId == productId).ToListAsync(cancellationToken);
            dbContext.ProductImages.RemoveRange(images);
            dbContext.Products.Remove(product);
        }

        await dbContext.SaveChangesAsync(cancellationToken);
        return true;
    }

    private async Task<int> ResolveCategoryIdAsync(string? categoryName, CancellationToken cancellationToken)
    {
        if (string.IsNullOrWhiteSpace(categoryName))
        {
            var defaultCat = await dbContext.ProductCategories.OrderBy(c => c.Id).FirstOrDefaultAsync(cancellationToken);
            return defaultCat?.Id ?? 1;
        }

        var trimmed = categoryName.Trim();
        var cat = await dbContext.ProductCategories
            .FirstOrDefaultAsync(c => c.Name == trimmed, cancellationToken);

        if (cat is not null) return cat.Id;

        // Create category if missing
        cat = new ProductCategory
        {
            Name = trimmed,
            Code = trimmed.ToLowerInvariant().Replace(' ', '_')
        };
        dbContext.ProductCategories.Add(cat);
        await dbContext.SaveChangesAsync(cancellationToken);
        return cat.Id;
    }

    private async Task<int?> ResolveStyleIdAsync(string? styleName, CancellationToken cancellationToken)
    {
        if (string.IsNullOrWhiteSpace(styleName)) return null;

        var trimmed = styleName.Trim();
        var style = await dbContext.Styles
            .FirstOrDefaultAsync(s => s.Name == trimmed || s.Code == trimmed.ToLowerInvariant(), cancellationToken);

        return style?.Id;
    }

    private static MerchantProductDto ToDto(Product p, string imageUrl)
    {
        var isSelling = p.IsAvailable && p.Status == "active";
        return new MerchantProductDto
        {
            Id = p.Id,
            Name = p.Name,
            Sku = p.Brand ?? $"SKU-{p.Id:D4}",
            Price = p.Price,
            Category = p.Category?.Name ?? "Khác",
            Style = p.Style?.Name ?? "Chung",
            Marketplace = "FashionAI",
            StoreUrl = p.ExternalUrl,
            Description = p.Description ?? string.Empty,
            ImageUrl = imageUrl,
            Status = isSelling ? "Đang bán" : "Tạm ẩn",
            IsAvailable = p.IsAvailable,
            CreatedAt = p.CreatedAt,
            UpdatedAt = p.UpdatedAt
        };
    }
}

