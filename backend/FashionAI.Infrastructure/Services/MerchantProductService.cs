using System.Text.Json;
using System.Text.RegularExpressions;
using FashionAI.Core.DTOs.Merchant;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Services;

public sealed class MerchantProductService(AppDbContext dbContext) : IMerchantProductService
{
    private const int MaxBase64ImageBytes = 2 * 1024 * 1024; // 2 MiB
    private static readonly Regex DataImageRegex = new(
        @"^data:image/(?<ext>jpeg|jpg|png|webp);base64,(?<data>[A-Za-z0-9+/=\s]+)$",
        RegexOptions.IgnoreCase | RegexOptions.Compiled);
    private static bool IsApprovedMerchantStatus(string? status) =>
        string.Equals(status, "verified", StringComparison.OrdinalIgnoreCase)
        || string.Equals(status, "active", StringComparison.OrdinalIgnoreCase);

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

    private async Task<int> GetApprovedMerchantIdOrThrowAsync(int userId, CancellationToken cancellationToken)
    {
        var merchant = await dbContext.Merchants.AsNoTracking()
            .FirstOrDefaultAsync(m => m.OwnerUserId == userId, cancellationToken);

        if (merchant is null)
        {
            throw new UnauthorizedAccessException("Tài khoản này chưa được liên kết với hồ sơ Merchant hợp lệ.");
        }

        if (!IsApprovedMerchantStatus(merchant.Status))
        {
            throw new UnauthorizedAccessException("Hồ sơ nhà bán hàng của bạn đang chờ Admin xét duyệt. Bạn chưa thể thêm, sửa hoặc xóa sản phẩm cho đến khi được phê duyệt.");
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
            else if (trimmedStatus.Equals("Tạm ẩn", StringComparison.OrdinalIgnoreCase) ||
                     trimmedStatus.Equals("Ngừng bán", StringComparison.OrdinalIgnoreCase) ||
                     trimmedStatus.Equals("inactive", StringComparison.OrdinalIgnoreCase))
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
        var merchantId = await GetApprovedMerchantIdOrThrowAsync(userId, cancellationToken);

        if (string.IsNullOrWhiteSpace(request.Name))
            throw new ArgumentException("Tên sản phẩm không được để trống.");
        if (request.Price < 0)
            throw new ArgumentException("Giá sản phẩm phải lớn hơn hoặc bằng 0.");

        var categoryId = await ResolveCategoryIdAsync(request.Category, cancellationToken);
        var styleId = await ResolveStyleIdAsync(request.Style, cancellationToken);
        var imageUrl = await NormalizeOrStoreImageUrlAsync(request.ImageUrl, cancellationToken);

        var isAvailable = IsSellingStatus(request.Status);
        var status = isAvailable ? "active" : "inactive";
        var garmentType = ResolveGarmentType(request.GarmentType, request.Category, request.Name, request.Description);
        var color = ResolveColor(request.Color, request.Name, request.Description);
        var pattern = ResolvePattern(request.Pattern, request.Name, request.Description);
        var styleTagsJson = BuildStyleTagsJson(request.Style, garmentType);
        var occasionsJson = BuildOccasionsJson(request.Occasion, request.Occasions, request.Style, garmentType, request.Description);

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
            GarmentType = garmentType,
            Color = color,
            Pattern = pattern,
            StyleTagsJson = styleTagsJson,
            OccasionsJson = occasionsJson,
            Status = status,
            IsAvailable = isAvailable,
            Currency = "VND",
            CreatedAt = DateTime.UtcNow,
            UpdatedAt = DateTime.UtcNow
        };

        dbContext.Products.Add(product);
        await dbContext.SaveChangesAsync(cancellationToken);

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
        var merchantId = await GetApprovedMerchantIdOrThrowAsync(userId, cancellationToken);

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
        var normalizedImageUrl = request.ImageUrl is not null
            ? await NormalizeOrStoreImageUrlAsync(request.ImageUrl, cancellationToken)
            : null;

        var isAvailable = request.Status is not null
            ? IsSellingStatus(request.Status)
            : product.IsAvailable;

        var effectiveCategory = !string.IsNullOrWhiteSpace(request.Category) ? request.Category : product.Category?.Name;
        var effectiveStyle = !string.IsNullOrWhiteSpace(request.Style) ? request.Style : product.Style?.Name;

        product.Name = request.Name.Trim();
        product.Price = request.Price;
        product.CategoryId = categoryId;
        product.StyleId = styleId ?? product.StyleId;
        product.Brand = !string.IsNullOrWhiteSpace(request.Sku) ? request.Sku.Trim() : product.Brand;
        product.ExternalUrl = request.StoreUrl?.Trim() ?? product.ExternalUrl;
        product.Description = request.Description?.Trim();
        product.GarmentType = ResolveGarmentType(request.GarmentType ?? product.GarmentType, effectiveCategory, product.Name, product.Description);
        product.Color = ResolveColor(request.Color ?? product.Color, product.Name, product.Description);
        product.Pattern = ResolvePattern(request.Pattern ?? product.Pattern, product.Name, product.Description);
        product.StyleTagsJson = BuildStyleTagsJson(effectiveStyle, product.GarmentType);
        product.OccasionsJson = BuildOccasionsJson(request.Occasion, request.Occasions, effectiveStyle, product.GarmentType, product.Description, product.OccasionsJson);
        product.IsAvailable = isAvailable;
        product.Status = isAvailable ? "active" : "inactive";
        product.UpdatedAt = DateTime.UtcNow;

        if (!string.IsNullOrWhiteSpace(normalizedImageUrl))
        {
            var existingImage = await dbContext.ProductImages
                .FirstOrDefaultAsync(img => img.ProductId == product.Id && img.SortOrder == 0, cancellationToken);

            if (existingImage is not null)
            {
                existingImage.ImageUrl = normalizedImageUrl;
            }
            else
            {
                dbContext.ProductImages.Add(new ProductImage
                {
                    ProductId = product.Id,
                    ImageUrl = normalizedImageUrl,
                    SortOrder = 0
                });
            }
        }

        await dbContext.SaveChangesAsync(cancellationToken);

        var reFetched = await dbContext.Products
            .AsNoTracking()
            .Include(p => p.Category)
            .Include(p => p.Style)
            .FirstAsync(p => p.Id == product.Id, cancellationToken);

        var updatedImage = await dbContext.ProductImages.AsNoTracking()
            .Where(img => img.ProductId == product.Id)
            .OrderBy(img => img.SortOrder)
            .Select(img => img.ImageUrl)
            .FirstOrDefaultAsync(cancellationToken) ?? string.Empty;

        return ToDto(reFetched, updatedImage);
    }

    public async Task<bool> DeleteProductAsync(int userId, int productId, CancellationToken cancellationToken)
    {
        var merchantId = await GetApprovedMerchantIdOrThrowAsync(userId, cancellationToken);

        var product = await dbContext.Products
            .FirstOrDefaultAsync(p => p.Id == productId && p.MerchantId == merchantId, cancellationToken);

        if (product is null) return false;

        // Historical recommendations, feedback, posts and campaigns retain this product.
        product.IsAvailable = false;
        product.Status = "inactive";
        product.UpdatedAt = DateTime.UtcNow;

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
        var code = trimmed.ToLowerInvariant().Replace(' ', '_');
        var style = await dbContext.Styles
            .FirstOrDefaultAsync(s => s.Name == trimmed || s.Code == code, cancellationToken);

        if (style is not null) return style.Id;

        style = new Style
        {
            Name = trimmed,
            Code = code
        };
        dbContext.Styles.Add(style);
        await dbContext.SaveChangesAsync(cancellationToken);
        return style.Id;
    }

    private static bool IsSellingStatus(string? status)
    {
        if (string.IsNullOrWhiteSpace(status)) return true;
        var s = status.Trim();
        return !(s.Equals("Tạm ẩn", StringComparison.OrdinalIgnoreCase) ||
                 s.Equals("Ngừng bán", StringComparison.OrdinalIgnoreCase) ||
                 s.Equals("inactive", StringComparison.OrdinalIgnoreCase) ||
                 s.Equals("hidden", StringComparison.OrdinalIgnoreCase) ||
                 s.Equals("deleted", StringComparison.OrdinalIgnoreCase));
    }

    private static async Task<string> NormalizeOrStoreImageUrlAsync(string? rawImageUrl, CancellationToken cancellationToken)
    {
        if (string.IsNullOrWhiteSpace(rawImageUrl))
            return string.Empty;

        var trimmed = rawImageUrl.Trim();
        var dataMatch = DataImageRegex.Match(trimmed);
        if (dataMatch.Success)
        {
            var ext = dataMatch.Groups["ext"].Value.ToLowerInvariant();
            if (ext == "jpeg") ext = "jpg";
            byte[] bytes;
            try
            {
                bytes = Convert.FromBase64String(dataMatch.Groups["data"].Value);
            }
            catch (FormatException ex)
            {
                throw new ArgumentException("Dữ liệu ảnh tải lên không hợp lệ.", ex);
            }

            if (bytes.Length == 0 || bytes.Length > MaxBase64ImageBytes)
            {
                throw new ArgumentException("Dung lượng ảnh sản phẩm phải từ 1 byte đến tối đa 2 MB.");
            }

            var uploadsDir = Path.Combine(Directory.GetCurrentDirectory(), "uploads", "products");
            Directory.CreateDirectory(uploadsDir);
            var fileName = $"{Guid.NewGuid():N}.{ext}";
            var filePath = Path.Combine(uploadsDir, fileName);
            await File.WriteAllBytesAsync(filePath, bytes, cancellationToken);

            var publicBase = (Environment.GetEnvironmentVariable("BACKEND_PUBLIC_BASE_URL") ?? "http://localhost:5000").TrimEnd('/');
            return $"{publicBase}/uploads/products/{fileName}";
        }

        if (trimmed.StartsWith("/uploads/", StringComparison.OrdinalIgnoreCase))
        {
            var publicBase = (Environment.GetEnvironmentVariable("BACKEND_PUBLIC_BASE_URL") ?? "http://localhost:5000").TrimEnd('/');
            return $"{publicBase}{trimmed}";
        }

        if (trimmed.Length <= 2048 &&
            Uri.TryCreate(trimmed, UriKind.Absolute, out var uri) &&
            (uri.Scheme == Uri.UriSchemeHttp || uri.Scheme == Uri.UriSchemeHttps) &&
            !string.IsNullOrWhiteSpace(uri.Host))
        {
            return trimmed;
        }

        throw new ArgumentException("URL hình ảnh sản phẩm không hợp lệ. Vui lòng nhập URL http(s):// hoặc tải tệp ảnh hợp lệ.");
    }

    private static string ResolveGarmentType(string? explicitGarmentType, string? category, string? name, string? description)
    {
        var raw = !string.IsNullOrWhiteSpace(explicitGarmentType) ? explicitGarmentType.Trim() : (category?.Trim() ?? "");
        var combined = $"{raw} {name} {description}".ToLowerInvariant();

        if (combined.Contains("đầm") || combined.Contains("váy liền") || combined.Contains("dress"))
            return "Dress";
        if (combined.Contains("chân váy") || combined.Contains("skirt"))
            return "Skirt";
        if (combined.Contains("quần short") || combined.Contains("quần đùi") || combined.Contains("shorts"))
            return "Shorts";
        if (combined.Contains("quần") || combined.Contains("trousers") || combined.Contains("pants") || combined.Contains("jeans"))
            return "Trousers";
        if (combined.Contains("sơ mi") || combined.Contains("shirt"))
            return "Shirt";
        if (combined.Contains("blouse") || combined.Contains("áo kiểu") || combined.Contains("peplum"))
            return "Blouse";
        if (combined.Contains("áo khoác") || combined.Contains("blazer") || combined.Contains("vest") || combined.Contains("jacket"))
            return "Blazer";
        if (combined.Contains("áo len") || combined.Contains("cardigan") || combined.Contains("sweater") || combined.Contains("dệt kim"))
            return "Sweater";
        if (combined.Contains("áo thun") || combined.Contains("áo phông") || combined.Contains("t-shirt") || combined.Contains("tee"))
            return "T-shirt";
        if (combined.Contains("jumpsuit") || combined.Contains("đồ bay"))
            return "Jumpsuit/Playsuit";
        if (combined.Contains("áo") || combined.Contains("top") || combined.Contains("croptop"))
            return "Top";

        return string.IsNullOrWhiteSpace(raw) ? "Clothing" : (raw.Length <= 80 ? raw : raw[..80]);
    }

    private static string ResolveColor(string? explicitColor, string? name, string? description)
    {
        if (!string.IsNullOrWhiteSpace(explicitColor) && !explicitColor.Trim().StartsWith('#'))
        {
            var trimmed = explicitColor.Trim();
            return trimmed.Length <= 80 ? trimmed : trimmed[..80];
        }

        var combined = $"{name} {description}".ToLowerInvariant();
        (string Keyword, string Canonical)[] colorMap =
        [
            ("trắng kem", "Trắng kem"),
            ("vàng kem", "Vàng kem"),
            ("xanh navy", "Xanh navy"),
            ("xanh dương", "Xanh dương"),
            ("xanh bò", "Xanh bò"),
            ("xanh lá", "Xanh lá"),
            ("xanh rêu", "Xanh rêu"),
            ("đỏ đô", "Đỏ đô"),
            ("hồng phấn", "Hồng phấn"),
            ("đen", "Đen"),
            ("black", "Đen"),
            ("trắng", "Trắng"),
            ("white", "Trắng"),
            ("be", "Be"),
            ("beige", "Be"),
            ("kem", "Kem"),
            ("cream", "Kem"),
            ("nâu", "Nâu"),
            ("brown", "Nâu"),
            ("xám", "Xám"),
            ("ghi", "Xám"),
            ("grey", "Xám"),
            ("đỏ", "Đỏ"),
            ("red", "Đỏ"),
            ("hồng", "Hồng"),
            ("pink", "Hồng"),
            ("vàng", "Vàng"),
            ("yellow", "Vàng"),
            ("xanh", "Xanh dương"),
            ("blue", "Xanh dương"),
            ("tím", "Tím"),
            ("cam", "Cam"),
        ];

        foreach (var (kw, canonical) in colorMap)
        {
            if (combined.Contains(kw))
                return canonical;
        }

        return "Đen";
    }

    private static string ResolvePattern(string? explicitPattern, string? name, string? description)
    {
        if (!string.IsNullOrWhiteSpace(explicitPattern))
        {
            var trimmed = explicitPattern.Trim();
            return trimmed.Length <= 80 ? trimmed : trimmed[..80];
        }

        var combined = $"{name} {description}".ToLowerInvariant();
        if (combined.Contains("hoa nhí") || combined.Contains("hoa") || combined.Contains("floral"))
            return "Hoa nhí";
        if (combined.Contains("kẻ sọc") || combined.Contains("sọc") || combined.Contains("stripe"))
            return "Kẻ sọc";
        if (combined.Contains("caro") || combined.Contains("check") || combined.Contains("plaid"))
            return "Kẻ caro";
        if (combined.Contains("chấm bi") || combined.Contains("dot"))
            return "Chấm bi";

        return "Trơn";
    }

    private static string BuildStyleTagsJson(string? styleName, string garmentType)
    {
        var tags = new List<string>();
        if (!string.IsNullOrWhiteSpace(styleName))
        {
            var s = styleName.Trim();
            tags.Add(s);
            var lower = s.ToLowerInvariant();
            if (lower is "smart casual" or "office" or "classic")
            {
                tags.Add("Công sở");
                tags.Add("Thanh lịch");
            }
            else if (lower is "minimalist" or "casual")
            {
                tags.Add("Tối giản");
                tags.Add("Trẻ trung");
            }
            else if (lower is "streetwear")
            {
                tags.Add("Năng động");
                tags.Add("Cá tính");
            }
        }
        if (garmentType is "Dress" or "Skirt" or "Blouse")
        {
            tags.Add("Nữ tính");
        }
        var distinct = tags.Where(t => !string.IsNullOrWhiteSpace(t)).Distinct(StringComparer.OrdinalIgnoreCase).Take(10).ToArray();
        return JsonSerializer.Serialize(distinct);
    }

    private static string BuildOccasionsJson(
        string? explicitOccasion,
        IReadOnlyList<string>? explicitOccasions,
        string? styleName,
        string garmentType,
        string? description,
        string? existingOccasionsJson = null)
    {
        var list = new List<string>();
        if (!string.IsNullOrWhiteSpace(explicitOccasion))
            list.Add(explicitOccasion.Trim());
        if (explicitOccasions is { Count: > 0 })
            list.AddRange(explicitOccasions.Where(o => !string.IsNullOrWhiteSpace(o)).Select(o => o.Trim()));

        if (list.Count == 0 && !string.IsNullOrWhiteSpace(existingOccasionsJson) && existingOccasionsJson != "[]")
        {
            list.AddRange(ParseJsonArray(existingOccasionsJson));
        }

        if (list.Count == 0)
        {
            var combined = $"{styleName} {garmentType} {description}".ToLowerInvariant();
            if (combined.Contains("office") || combined.Contains("smart casual") || combined.Contains("classic") ||
                combined.Contains("công sở") || combined.Contains("đi làm") || garmentType is "Shirt" or "Blazer" or "Trousers")
            {
                list.Add("Đi làm");
                list.Add("Công sở");
            }
            if (combined.Contains("tiệc") || combined.Contains("party") || garmentType is "Dress")
            {
                list.Add("Dự tiệc");
                list.Add("Dạo phố");
            }
            if (list.Count == 0 || combined.Contains("casual") || combined.Contains("minimalist") || combined.Contains("dạo phố"))
            {
                list.Add("Dạo phố");
            }
        }

        var distinct = list.Distinct(StringComparer.OrdinalIgnoreCase).Take(10).ToArray();
        return JsonSerializer.Serialize(distinct);
    }

    private static IReadOnlyList<string> ParseJsonArray(string? json)
    {
        if (string.IsNullOrWhiteSpace(json)) return [];
        try
        {
            var parsed = JsonSerializer.Deserialize<List<string>>(json);
            return parsed?.Where(x => !string.IsNullOrWhiteSpace(x)).ToArray() ?? [];
        }
        catch
        {
            return [];
        }
    }

    private static MerchantProductDto ToDto(Product p, string imageUrl)
    {
        var isSelling = p.IsAvailable && p.Status == "active";
        var occasions = ParseJsonArray(p.OccasionsJson);
        return new MerchantProductDto
        {
            Id = p.Id,
            Name = p.Name,
            Sku = p.Brand ?? $"SKU-{p.Id:D4}",
            Price = p.Price,
            Category = p.Category?.Name ?? "Khác",
            GarmentType = p.GarmentType ?? p.Category?.Name ?? "Clothing",
            Color = p.Color ?? string.Empty,
            Pattern = p.Pattern ?? "Trơn",
            Style = p.Style?.Name ?? "Chung",
            Occasion = occasions.FirstOrDefault() ?? "Dạo phố",
            Occasions = occasions,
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

