using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;
using FashionAI.Core.Catalog;
using FashionAI.Core.Entities;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Catalog;

public class CatalogExperienceService(CatalogDbContext db, ICatalogProductService products) : ICatalogExperienceService
{
    private static string Text(string text) => new string(text.ToLowerInvariant().Replace('đ', 'd')
        .Normalize(NormalizationForm.FormD).Where(c => CharUnicodeInfo.GetUnicodeCategory(c) != UnicodeCategory.NonSpacingMark).ToArray());
    private static string SearchText(CatalogProductResponse p) => Text(string.Join(' ', new[] { p.Name, p.Category, p.Style, p.Description ?? "" }.Concat(p.Tags)));

    public async Task<IReadOnlyList<CatalogProductResponse>> DiscoverAsync(string? query, string? tag, CancellationToken ct)
    {
        var words = Text(query ?? "").Split(' ', StringSplitOptions.RemoveEmptyEntries);
        return (await products.ListAsync(ct)).Where(p => p.IsActive && !p.IsSample && words.All(w => SearchText(p).Contains(w)) &&
            (string.IsNullOrWhiteSpace(tag) || p.Tags.Append(p.Style).Append(p.Category).Any(t => Text(t) == Text(tag))))
            .ToList();
    }

    public async Task<SuggestionsResponse> SuggestAsync(string? query, string? color, int? productId, CancellationToken ct)
    {
        var settings = await SettingsAsync(ct);
        CatalogProductResponse? selected = productId.HasValue ? await products.GetAsync(productId.Value, ct) : null;
        var words = Text(query ?? (selected is null ? "" : string.Join(' ', selected.Tags.Append(selected.Style).Append(selected.Category))))
            .Split(' ', StringSplitOptions.RemoveEmptyEntries).Distinct().ToArray();
        var requestedColor = color ?? selected?.Color;
        if (requestedColor is not null && !Regex.IsMatch(requestedColor, "^#[a-fA-F0-9]{6}$"))
            throw new CatalogException(400, "Màu phải có dạng #rrggbb.");
        static int[] Rgb(string hex) => [Convert.ToInt32(hex.Substring(1, 2), 16), Convert.ToInt32(hex.Substring(3, 2), 16), Convert.ToInt32(hex.Substring(5, 2), 16)];
        var target = requestedColor is null ? null : Rgb(requestedColor);
        var candidates = (await products.ListAsync(ct)).Where(p => p.IsActive && !p.IsSample && p.Id != productId).Select(p =>
        {
            var matched = words.Count(w => SearchText(p).Contains(w));
            var metadataScore = words.Length == 0 ? 0 : (double)matched / words.Length;
            var rgb = Rgb(p.Color);
            var colorScore = target is null ? 0 : 1 - Math.Sqrt(rgb.Select((v, i) => Math.Pow(v - target[i], 2)).Sum()) / 441.673;
            var score = target is null ? metadataScore : words.Length == 0 ? colorScore : metadataScore * .7 + colorScore * .3;
            return new SuggestedProduct(p, Math.Round(Math.Clamp(score, 0, 1), 3), target is not null ? "Gần màu ảnh/màu đã chọn" : matched > 0 ? "Phù hợp từ khóa và tag" : "Sản phẩm đang hiển thị");
        }).OrderByDescending(p => p.Score).ThenByDescending(p => p.Product.Stock > 0).Take(settings.RecommendationLimit).ToList();
        var tags = selected is null ? candidates.SelectMany(p => p.Product.Tags.Append(p.Product.Style).Append(p.Product.Category)) : selected.Tags.Append(selected.Style).Append(selected.Category);
        return new SuggestionsResponse("metadata-and-color", tags.Where(t => !string.IsNullOrWhiteSpace(t)).Distinct(StringComparer.OrdinalIgnoreCase).Take(12).ToArray(), candidates);
    }

    public async Task<CatalogProductResponse> UpdateStockAsync(int id, StockUpdateRequest request, CancellationToken ct)
    {
        var count = await db.Products.Where(p => p.Id == id && p.FashionDetails != null && (p.Stock ?? 0) == request.ExpectedStock)
            .ExecuteUpdateAsync(set => set.SetProperty(p => p.Stock, request.Stock), ct);
        if (count == 0)
        {
            if (!await db.Products.AnyAsync(p => p.Id == id && p.FashionDetails != null, ct)) throw new CatalogException(404, "Không tìm thấy sản phẩm.");
            throw new CatalogException(409, "Tồn kho đã được thay đổi ở phiên khác. Hãy tải lại dữ liệu.");
        }
        return await products.GetAsync(id, ct);
    }

    public async Task<StoreSettingsResponse> SettingsAsync(CancellationToken ct)
    {
        var settings = await db.CatalogStoreSettings.AsNoTracking().SingleAsync(x => x.Id == 1, ct);
        return new(settings.StoreName, settings.LowStockThreshold, settings.RecommendationLimit, settings.Revision);
    }
    public async Task<StoreSettingsResponse> SaveSettingsAsync(StoreSettingsRequest request, CancellationToken ct)
    {
        var settings = await db.CatalogStoreSettings.SingleAsync(x => x.Id == 1, ct);
        if (settings.Revision != request.Revision) throw new CatalogException(409, "Cấu hình đã thay đổi. Hãy tải lại dữ liệu.");
        if (string.IsNullOrWhiteSpace(request.StoreName)) throw new CatalogException(400, "Tên cửa hàng là bắt buộc.");
        settings.StoreName = request.StoreName.Trim(); settings.LowStockThreshold = request.LowStockThreshold;
        settings.RecommendationLimit = request.RecommendationLimit; settings.Revision++;
        try { await db.SaveChangesAsync(ct); }
        catch (DbUpdateConcurrencyException) { throw new CatalogException(409, "Cấu hình đã thay đổi. Hãy tải lại dữ liệu."); }
        return await SettingsAsync(ct);
    }

    private IQueryable<CatalogLook> Looks => db.CatalogLooks.Include(l => l.Pins).ThenInclude(p => p.Product)
        .ThenInclude(p => p.Category).Include(l => l.Pins).ThenInclude(p => p.Product).ThenInclude(p => p.FashionDetails);
    private static LookResponse MapLook(CatalogLook look, string storeName) => new(look.Id, look.Title, look.Caption,
        look.ImageUrl, storeName, look.CreatedAt, look.Pins.Where(p => p.Product.IsActive == true && p.Product.FashionDetails != null && !CatalogSamples.IsSample(p.Product.Slug, p.Product.FashionDetails.StoreUrl))
            .Select(p => new LookPinResponse(p.ProductId, p.X, p.Y, CatalogProductService.Map(p.Product))).ToList());
    public async Task<IReadOnlyList<LookResponse>> LooksAsync(CancellationToken ct)
    {
        var settings = await SettingsAsync(ct);
        return (await Looks.AsNoTracking().OrderByDescending(l => l.Id).Take(100).ToListAsync(ct)).Select(l => MapLook(l, settings.StoreName)).ToList();
    }
    public async Task<LookResponse> SaveLookAsync(int? id, string authorId, SaveLookRequest request, CancellationToken ct)
    {
        var look = id.HasValue ? await Looks.SingleOrDefaultAsync(l => l.Id == id, ct) ?? throw new CatalogException(404, "Không tìm thấy ảnh phối đồ.")
            : new CatalogLook { AuthorId = authorId };
        if (look.AuthorId != authorId) throw new CatalogException(403, "Bạn không có quyền sửa ảnh này.");
        if (string.IsNullOrWhiteSpace(request.Title) || request.Pins.Length == 0 || request.Pins.Select(p => p.ProductId).Distinct().Count() != request.Pins.Length)
            throw new CatalogException(400, "Nhập tiêu đề và ghim mỗi sản phẩm một lần.");
        var ids = request.Pins.Select(p => p.ProductId).ToArray();
        var validProducts = await db.Products.Include(p => p.Category).Include(p => p.FashionDetails)
            .Where(p => ids.Contains(p.Id) && p.IsActive == true && p.FashionDetails != null).ToListAsync(ct);
        if (validProducts.Count != ids.Length) throw new CatalogException(400, "Chỉ ghim sản phẩm tồn tại và đang hiển thị.");
        if (validProducts.Any(p => CatalogSamples.IsSample(p.Slug, p.FashionDetails!.StoreUrl)))
            throw new CatalogException(400, "Sản phẩm đang dùng liên kết mẫu. Hãy cập nhật liên kết mua hàng thật trước khi ghim.");
        look.Title = request.Title.Trim(); look.Caption = request.Caption?.Trim() ?? ""; look.ImageUrl = CatalogImage.Normalize(request.ImageUrl);
        // Reuse pins to avoid replacing an existing unique (LookId, ProductId) pair in one save.
        foreach (var removed in look.Pins.Where(p => !ids.Contains(p.ProductId)).ToArray()) look.Pins.Remove(removed);
        foreach (var pin in request.Pins)
        {
            var saved = look.Pins.SingleOrDefault(p => p.ProductId == pin.ProductId);
            if (saved is null) { saved = new CatalogLookPin { ProductId = pin.ProductId, Product = validProducts.Single(p => p.Id == pin.ProductId) }; look.Pins.Add(saved); }
            saved.X = pin.X; saved.Y = pin.Y;
        }
        if (!id.HasValue) db.CatalogLooks.Add(look);
        await db.SaveChangesAsync(ct);
        return MapLook(look, (await SettingsAsync(ct)).StoreName);
    }
    public async Task DeleteLookAsync(int id, string authorId, CancellationToken ct)
    {
        var look = await db.CatalogLooks.SingleOrDefaultAsync(l => l.Id == id, ct) ?? throw new CatalogException(404, "Không tìm thấy ảnh phối đồ.");
        if (look.AuthorId != authorId) throw new CatalogException(403, "Bạn không có quyền xóa ảnh này.");
        db.CatalogLooks.Remove(look); await db.SaveChangesAsync(ct);
    }
}
