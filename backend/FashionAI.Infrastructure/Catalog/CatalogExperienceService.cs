using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;
using FashionAI.Core.Catalog;
using FashionAI.Core.Entities;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Catalog;

public sealed class CatalogExperienceService(AppDbContext db, ICatalogProductService products) : ICatalogExperienceService
{
    private static string Text(string text) => new(text.ToLowerInvariant().Replace('đ', 'd')
        .Normalize(NormalizationForm.FormD)
        .Where(character => CharUnicodeInfo.GetUnicodeCategory(character) != UnicodeCategory.NonSpacingMark)
        .ToArray());

    private static string SearchText(CatalogProductResponse product) =>
        Text(string.Join(' ', new[] { product.Name, product.Category, product.Style, product.Description ?? "" }.Concat(product.Tags)));

    public async Task<IReadOnlyList<CatalogProductResponse>> DiscoverAsync(string? query, string? tag, CancellationToken ct)
    {
        var words = Text(query ?? "").Split(' ', StringSplitOptions.RemoveEmptyEntries);
        return (await products.ListAsync(ct))
            .Where(product => product.IsActive && !product.IsSample &&
                words.All(word => SearchText(product).Contains(word)) &&
                (string.IsNullOrWhiteSpace(tag) || product.Tags.Append(product.Style).Append(product.Category)
                    .Any(value => Text(value) == Text(tag))))
            .ToArray();
    }

    public async Task<SuggestionsResponse> SuggestAsync(string? query, string? color, int? productId, CancellationToken ct)
    {
        var selected = productId.HasValue ? await products.GetAsync(productId.Value, ct) : null;
        var settings = selected is null ? null : await db.Products.Where(p => p.Id == selected.Id)
            .Join(db.CatalogStoreSettings, p => (int?)p.MerchantId, s => s.MerchantId, (p, s) => (int?)s.RecommendationLimit)
            .FirstOrDefaultAsync(ct);
        var limit = settings ?? (await SettingsAsync(null, ct)).RecommendationLimit;
        var words = Text(query ?? (selected is null
                ? ""
                : string.Join(' ', selected.Tags.Append(selected.Style).Append(selected.Category))))
            .Split(' ', StringSplitOptions.RemoveEmptyEntries).Distinct().ToArray();
        var requestedColor = color ?? selected?.Color;
        if (requestedColor is not null && !Regex.IsMatch(requestedColor, "^#[a-fA-F0-9]{6}$"))
            throw new CatalogException(400, "Màu phải có dạng #rrggbb.");

        static int[] Rgb(string hex) => [
            Convert.ToInt32(hex.Substring(1, 2), 16),
            Convert.ToInt32(hex.Substring(3, 2), 16),
            Convert.ToInt32(hex.Substring(5, 2), 16)];

        var target = requestedColor is null ? null : Rgb(requestedColor);
        var candidates = (await products.ListAsync(ct))
            .Where(product => product.IsActive && !product.IsSample && product.Id != productId)
            .Select(product =>
            {
                var matched = words.Count(word => SearchText(product).Contains(word));
                var metadataScore = words.Length == 0 ? 0 : (double)matched / words.Length;
                var rgb = Rgb(product.Color);
                var colorScore = target is null ? 0 : 1 - Math.Sqrt(rgb.Select((value, index) =>
                    Math.Pow(value - target[index], 2)).Sum()) / 441.673;
                var score = target is null ? metadataScore : words.Length == 0
                    ? colorScore
                    : metadataScore * .7 + colorScore * .3;
                return new SuggestedProduct(product, Math.Round(Math.Clamp(score, 0, 1), 3),
                    target is not null ? "Gần màu ảnh/màu đã chọn" : matched > 0 ? "Phù hợp từ khóa và tag" : "Sản phẩm đang hiển thị");
            })
            .OrderByDescending(product => product.Score)
            .ThenByDescending(product => product.Product.Stock > 0)
            .Take(limit)
            .ToArray();
        var tags = selected is null
            ? candidates.SelectMany(product => product.Product.Tags.Append(product.Product.Style).Append(product.Product.Category))
            : selected.Tags.Append(selected.Style).Append(selected.Category);
        return new SuggestionsResponse("metadata-and-color",
            tags.Where(value => !string.IsNullOrWhiteSpace(value)).Distinct(StringComparer.OrdinalIgnoreCase).Take(12).ToArray(),
            candidates);
    }

    private async Task<CatalogStoreSettings> LoadSettingsAsync(int? ownerId, CancellationToken ct)
    {
        if (ownerId is null)
            return await db.CatalogStoreSettings.SingleAsync(s => s.Id == 1 && s.MerchantId == null, ct);

        var shop = await db.Merchants.Where(m => m.OwnerUserId == ownerId && (m.Status == "verified" || m.Status == "active"))
            .OrderBy(m => m.Id).Select(m => new { m.Id, m.ShopName }).FirstOrDefaultAsync(ct)
            ?? throw new CatalogException(403, "Cửa hàng chưa được phê duyệt.");
        return await db.CatalogStoreSettings.SingleOrDefaultAsync(s => s.MerchantId == shop.Id, ct)
            ?? new CatalogStoreSettings { MerchantId = shop.Id, StoreName = shop.ShopName.Length <= 150 ? shop.ShopName : shop.ShopName[..150] };
    }

    private static StoreSettingsResponse ToSettings(CatalogStoreSettings s) =>
        new(s.StoreName, s.LowStockThreshold, s.RecommendationLimit, s.Revision);

    public async Task<StoreSettingsResponse> SettingsAsync(int? ownerId, CancellationToken ct) =>
        ToSettings(await LoadSettingsAsync(ownerId, ct));

    public async Task<StoreSettingsResponse> SaveSettingsAsync(int? ownerId, StoreSettingsRequest request, CancellationToken ct)
    {
        var settings = await LoadSettingsAsync(ownerId, ct);
        if (settings.Revision != request.Revision)
            throw new CatalogException(409, "Cấu hình đã thay đổi. Hãy tải lại dữ liệu.");
        if (string.IsNullOrWhiteSpace(request.StoreName))
            throw new CatalogException(400, "Tên cửa hàng là bắt buộc.");
        if (settings.Id == 0) db.CatalogStoreSettings.Add(settings);
        settings.StoreName = request.StoreName.Trim();
        settings.LowStockThreshold = request.LowStockThreshold;
        settings.RecommendationLimit = request.RecommendationLimit;
        settings.Revision++;
        try
        {
            await db.SaveChangesAsync(ct);
        }
        catch (DbUpdateConcurrencyException)
        {
            throw new CatalogException(409, "Cấu hình đã thay đổi. Hãy tải lại dữ liệu.");
        }
        catch (DbUpdateException error) when (error.InnerException is Microsoft.Data.SqlClient.SqlException { Number: 2601 or 2627 })
        {
            throw new CatalogException(409, "Cấu hình đã thay đổi. Hãy tải lại dữ liệu.");
        }
        return ToSettings(settings);
    }

    private IQueryable<CatalogLook> Looks => db.CatalogLooks
        .Include(look => look.Pins).ThenInclude(pin => pin.Product).ThenInclude(product => product.Category)
        .Include(look => look.Pins).ThenInclude(pin => pin.Product).ThenInclude(product => product.Style)
        .Include(look => look.Pins).ThenInclude(pin => pin.Product).ThenInclude(product => product.Merchant);

    private static LookResponse MapLook(CatalogLook look, string storeName, IReadOnlyDictionary<int, string> images)
    {
        var pins = look.Pins
            .Where(pin => pin.Product.Status == "active" && pin.Product.IsAvailable &&
                pin.Product.Merchant != null &&
                (string.Equals(pin.Product.Merchant.Status, "verified", StringComparison.OrdinalIgnoreCase) ||
                 string.Equals(pin.Product.Merchant.Status, "active", StringComparison.OrdinalIgnoreCase)) &&
                !CatalogSamples.IsSample(pin.Product.Slug ?? $"product-{pin.Product.Id}", pin.Product.ExternalUrl))
            .Select(pin => new LookPinResponse(pin.ProductId, pin.X, pin.Y,
                CatalogProductService.Map(pin.Product, images.GetValueOrDefault(pin.ProductId))))
            .ToArray();
        return new(look.Id, look.Title, look.Caption, look.ImageUrl, storeName, look.CreatedAt, pins);
    }

    public async Task<IReadOnlyList<LookResponse>> LooksAsync(CancellationToken ct)
    {
        var settings = await SettingsAsync(null, ct);
        var looks = await Looks.AsNoTracking().OrderByDescending(look => look.Id).Take(100).ToListAsync(ct);
        var productIds = looks.SelectMany(look => look.Pins).Select(pin => pin.ProductId).Distinct().ToArray();
        var images = await LoadImagesAsync(productIds, ct);
        var authorIds = looks.Select(l => Guid.TryParse(l.AuthorId, out var id) ? id : Guid.Empty).Distinct().ToArray();
        var stores = await (from merchant in db.Merchants
            where authorIds.Contains(merchant.OwnerUser.PublicId)
            join config in db.CatalogStoreSettings on (int?)merchant.Id equals config.MerchantId into configs
            from config in configs.DefaultIfEmpty()
            orderby merchant.Id
            select new { merchant.OwnerUser.PublicId, Name = config == null ? merchant.ShopName : config.StoreName }).ToListAsync(ct);
        var names = stores.GroupBy(s => s.PublicId).ToDictionary(g => g.Key, g => g.First().Name);
        return looks.Select(look => MapLook(look, Guid.TryParse(look.AuthorId, out var id)
            ? names.GetValueOrDefault(id, settings.StoreName) : settings.StoreName, images)).ToArray();
    }

    public async Task<CatalogShopResponse> ShopAsync(int ownerUserId, int page, bool isOwner, CancellationToken ct)
    {
        const int pageSize = 8;
        var shop = await db.Merchants.AsNoTracking()
            .Where(merchant => merchant.OwnerUserId == ownerUserId && merchant.OwnerUser.Status == "active" &&
                (merchant.Status == "verified" || merchant.Status == "active"))
            .OrderBy(merchant => merchant.Id)
            .Select(merchant => new { merchant.Id, merchant.ShopName, merchant.OwnerUser.PublicId })
            .FirstOrDefaultAsync(ct)
            ?? throw new CatalogException(isOwner ? 403 : 404, "Không tìm thấy cửa hàng đã được duyệt.");

        var storeName = await db.CatalogStoreSettings.AsNoTracking().Where(settings => settings.MerchantId == shop.Id)
            .Select(settings => settings.StoreName).SingleOrDefaultAsync(ct) ?? shop.ShopName;
        var authorId = shop.PublicId.ToString();
        var looks = await Looks.AsNoTracking().Where(look => look.AuthorId == authorId)
            .OrderByDescending(look => look.Id).Skip((page - 1) * pageSize).Take(pageSize + 1).ToListAsync(ct);
        var pageLooks = looks.Take(pageSize).ToArray();
        var images = await LoadImagesAsync(pageLooks.SelectMany(look => look.Pins).Select(pin => pin.ProductId), ct);
        var shopProducts = await products.ListPublicByMerchantAsync(shop.Id, ct);
        return new(ownerUserId, storeName, shopProducts.Where(product => !product.IsSample).ToArray(),
            pageLooks.Select(look => MapLook(look, storeName, images)).ToArray(), looks.Count > pageSize);
    }

    public async Task<LookResponse> SaveLookAsync(int? id, string authorId, bool isAdmin, SaveLookRequest request, CancellationToken ct)
    {
        var look = id.HasValue
            ? await Looks.SingleOrDefaultAsync(item => item.Id == id.Value, ct)
                ?? throw new CatalogException(404, "Không tìm thấy ảnh phối đồ.")
            : new CatalogLook { AuthorId = authorId };
        if (!string.Equals(look.AuthorId, authorId, StringComparison.Ordinal))
            throw new CatalogException(403, "Bạn không có quyền sửa ảnh này.");
        if (string.IsNullOrWhiteSpace(request.Title) || request.Pins.Length == 0 ||
            request.Pins.Select(pin => pin.ProductId).Distinct().Count() != request.Pins.Length)
            throw new CatalogException(400, "Nhập tiêu đề và ghim mỗi sản phẩm một lần.");

        var ids = request.Pins.Select(pin => pin.ProductId).ToArray();
        int? ownerId = null;
        if (!isAdmin)
        {
            var publicId = Guid.Parse(authorId);
            ownerId = await db.Merchants.Where(m => m.OwnerUser.PublicId == publicId && (m.Status == "verified" || m.Status == "active"))
                .Select(m => (int?)m.OwnerUserId).FirstOrDefaultAsync(ct) ?? throw new CatalogException(403, "Cửa hàng chưa được duyệt.");
        }
        var validProducts = await db.Products
            .Include(product => product.Category)
            .Include(product => product.Style)
            .Include(product => product.Merchant)
            .Where(product => (ownerId == null || product.Merchant.OwnerUserId == ownerId) && ids.Contains(product.Id) && product.Status == "active" && product.IsAvailable &&
                (product.Merchant.Status == "verified" || product.Merchant.Status == "active"))
            .ToListAsync(ct);
        if (validProducts.Count != ids.Length)
            throw new CatalogException(400, "Chỉ ghim sản phẩm tồn tại, đang hiển thị và thuộc cửa hàng đã được Admin xét duyệt.");
        if (validProducts.Any(product => CatalogSamples.IsSample(
                product.Slug ?? $"product-{product.Id}", product.ExternalUrl)))
            throw new CatalogException(400, "Sản phẩm đang dùng liên kết mẫu. Hãy cập nhật liên kết mua hàng thật trước khi ghim.");

        look.Title = request.Title.Trim();
        look.Caption = request.Caption?.Trim() ?? "";
        look.ImageUrl = CatalogImage.Normalize(request.ImageUrl);
        foreach (var removed in look.Pins.Where(pin => !ids.Contains(pin.ProductId)).ToArray())
            look.Pins.Remove(removed);
        foreach (var pin in request.Pins)
        {
            var saved = look.Pins.SingleOrDefault(item => item.ProductId == pin.ProductId);
            if (saved is null)
            {
                saved = new CatalogLookPin
                {
                    ProductId = pin.ProductId,
                    Product = validProducts.Single(product => product.Id == pin.ProductId)
                };
                look.Pins.Add(saved);
            }
            saved.X = pin.X;
            saved.Y = pin.Y;
        }
        if (!id.HasValue) db.CatalogLooks.Add(look);
        await db.SaveChangesAsync(ct);
        var imageMap = await LoadImagesAsync(ids, ct);
        return MapLook(look, (await SettingsAsync(ownerId, ct)).StoreName, imageMap);
    }

    public async Task DeleteLookAsync(int id, string authorId, bool isAdmin, CancellationToken ct)
    {
        if (!isAdmin)
        {
            var publicId = Guid.Parse(authorId);
            if (!await db.Merchants.AnyAsync(merchant => merchant.OwnerUser.PublicId == publicId &&
                (merchant.Status == "verified" || merchant.Status == "active"), ct))
                throw new CatalogException(403, "Cửa hàng chưa được duyệt.");
        }
        var look = await db.CatalogLooks.SingleOrDefaultAsync(item => item.Id == id, ct)
            ?? throw new CatalogException(404, "Không tìm thấy ảnh phối đồ.");
        if (!string.Equals(look.AuthorId, authorId, StringComparison.Ordinal))
            throw new CatalogException(403, "Bạn không có quyền xóa ảnh này.");
        db.CatalogLooks.Remove(look);
        await db.SaveChangesAsync(ct);
    }

    private async Task<Dictionary<int, string>> LoadImagesAsync(IEnumerable<int> productIds, CancellationToken ct)
    {
        var ids = productIds.ToArray();
        if (ids.Length == 0) return [];
        var rows = await db.ProductImages.AsNoTracking()
            .Where(image => ids.Contains(image.ProductId))
            .OrderBy(image => image.SortOrder).ThenBy(image => image.Id)
            .Select(image => new { image.ProductId, image.ImageUrl })
            .ToListAsync(ct);
        return rows.GroupBy(image => image.ProductId)
            .ToDictionary(group => group.Key, group => group.First().ImageUrl);
    }
}
