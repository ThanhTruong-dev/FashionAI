using System.ComponentModel.DataAnnotations;
using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;
using Category = FashionAI.Core.Entities.ProductCategory;
using FashionAI.Infrastructure.Data;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.API.Controllers;

[Microsoft.AspNetCore.Authorization.Authorize(Roles = "Merchant,Admin")]
[ApiController]
[TypeFilter(typeof(FashionAI.API.CatalogResponseFilter))]
[Route("api/v1/categories")]
public class CategoriesController(AppDbContext db) : ControllerBase
{
    [HttpGet]
    [Microsoft.AspNetCore.Authorization.AllowAnonymous]
    public async Task<IActionResult> List([FromQuery] string? search, [FromQuery] bool? isActive,
        [FromQuery, Range(1, int.MaxValue)] int? parentCategoryId,
        [FromQuery] bool fashion = false,
        [FromQuery, Range(1, int.MaxValue)] int page = 1,
        [FromQuery, Range(1, 100)] int pageSize = 20, CancellationToken cancellationToken = default)
    {
        var query = db.ProductCategories.AsNoTracking();
        // ProductCategories is the canonical FashionAI catalog; the legacy catalog
        // used a separate "fashion-" slug convention that no longer applies.
        if (!string.IsNullOrWhiteSpace(search)) query = query.Where(c => c.Name.Contains(search.Trim()));
        if (isActive.HasValue) query = query.Where(c => c.IsActive == isActive.Value);
        if (parentCategoryId.HasValue) query = query.Where(c => c.ParentId == parentCategoryId.Value);
        var total = await query.CountAsync(cancellationToken);
        var items = await query.OrderBy(c => c.Name).ThenBy(c => c.Id)
            .Skip((int)Math.Min((long)(page - 1) * pageSize, int.MaxValue)).Take(pageSize)
            .Select(c => new CategoryResponse(c.Id, c.Name, c.Code, c.Description,
                c.ParentId, c.IsActive, c.CreatedAt, db.Products.Count(p => p.CategoryId == c.Id)))
            .ToListAsync(cancellationToken);
        return Ok(new { items, total, page, pageSize });
    }

    [HttpGet("{id:int:min(1)}")]
    [Microsoft.AspNetCore.Authorization.AllowAnonymous]
    public async Task<IActionResult> Get(int id, CancellationToken cancellationToken)
    {
        var category = await db.ProductCategories.AsNoTracking().Where(c => c.Id == id)
            .Select(c => new CategoryResponse(c.Id, c.Name, c.Code, c.Description,
                c.ParentId, c.IsActive, c.CreatedAt, db.Products.Count(p => p.CategoryId == c.Id)))
            .SingleOrDefaultAsync(cancellationToken);
        return category is null ? NotFound() : Ok(category);
    }

    [HttpPost]
    public async Task<IActionResult> Create(CategoryRequest request, CancellationToken cancellationToken)
    {
        var slug = NormalizeSlug(string.IsNullOrWhiteSpace(request.Slug) ? request.Name : request.Slug);
        if (request.FashionCatalog && !slug.StartsWith("fashion-", StringComparison.Ordinal)) slug = "fashion-" + slug;
        var error = await Validate(request, slug, null, cancellationToken);
        if (error is not null) return error;
        var category = new Category { CreatedAt = DateTime.UtcNow, UpdatedAt = DateTime.UtcNow };
        Apply(category, request, slug);
        db.ProductCategories.Add(category);
        var failure = await Save(cancellationToken);
        if (failure is not null) return failure;
        return CreatedAtAction(nameof(Get), new { id = category.Id }, ToResponse(category, 0));
    }

    [HttpPut("{id:int:min(1)}")]
    public async Task<IActionResult> Update(int id, CategoryRequest request, CancellationToken cancellationToken)
    {
        // Serialize hierarchy edits so concurrent requests cannot introduce a cycle.
        await using var transaction = await db.Database.BeginTransactionAsync(System.Data.IsolationLevel.Serializable, cancellationToken);
        var category = await db.ProductCategories.FindAsync([id], cancellationToken);
        if (category is null) return NotFound();
        var slug = NormalizeSlug(string.IsNullOrWhiteSpace(request.Slug) ? request.Name : request.Slug);
        if (request.FashionCatalog && !slug.StartsWith("fashion-", StringComparison.Ordinal)) slug = "fashion-" + slug;
        var error = await Validate(request, slug, id, cancellationToken);
        if (error is not null) return error;
        Apply(category, request, slug);
        var failure = await Save(cancellationToken);
        if (failure is not null) return failure;
        await transaction.CommitAsync(cancellationToken);
        return Ok(ToResponse(category, await db.Products.CountAsync(p => p.CategoryId == id, cancellationToken)));
    }

    [HttpDelete("{id:int:min(1)}")]
    public async Task<IActionResult> Delete(int id, CancellationToken cancellationToken)
    {
        var category = await db.ProductCategories.FindAsync([id], cancellationToken);
        if (category is null) return NotFound();
        if (await db.ProductCategories.AnyAsync(c => c.ParentId == id, cancellationToken)
            || await db.Products.AnyAsync(p => p.CategoryId == id, cancellationToken))
            return Conflict(new { message = "Không thể xóa danh mục có danh mục con hoặc sản phẩm." });
        db.ProductCategories.Remove(category);
        var failure = await Save(cancellationToken);
        return failure ?? (IActionResult)NoContent();
    }

    private async Task<IActionResult?> Validate(CategoryRequest request, string slug, int? id, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(request.Name) || slug.Length is 0 or > 150)
            return BadRequest(new { message = "Tên và slug hợp lệ là bắt buộc; slug tối đa 150 ký tự." });
        if (await db.ProductCategories.AnyAsync(c => c.Code == slug && c.Id != id, ct))
            return Conflict(new { message = "Slug danh mục đã tồn tại." });
        var visited = new HashSet<int>();
        var parentId = request.ParentCategoryId;
        while (parentId.HasValue)
        {
            if (parentId == id || !visited.Add(parentId.Value))
                return BadRequest(new { message = "Quan hệ danh mục cha–con không được tạo vòng lặp." });
            var parent = await db.ProductCategories.AsNoTracking().SingleOrDefaultAsync(c => c.Id == parentId.Value, ct);
            if (parent is null) return BadRequest(new { message = "Danh mục cha không tồn tại." });
            parentId = parent.ParentId;
        }
        return null;
    }

    private async Task<IActionResult?> Save(CancellationToken ct)
    {
        try { await db.SaveChangesAsync(ct); return null; }
        catch (DbUpdateException ex) when (ex.InnerException is SqlException { Number: 2601 or 2627 })
        { return Conflict(new { message = "Slug danh mục đã tồn tại." }); }
        catch (DbUpdateException ex) when (ex.InnerException is SqlException { Number: 547 })
        { return Conflict(new { message = "Danh mục đang được sử dụng hoặc danh mục cha không còn tồn tại." }); }
    }

    private static void Apply(Category category, CategoryRequest request, string slug)
    {
        category.Name = request.Name.Trim();
        category.Code = slug;
        category.Description = request.Description?.Trim();
        category.ParentId = request.ParentCategoryId;
        category.IsActive = request.IsActive;
        category.UpdatedAt = DateTime.UtcNow;
    }

    private static CategoryResponse ToResponse(Category c, int count) =>
        new(c.Id, c.Name, c.Code, c.Description, c.ParentId, c.IsActive, c.CreatedAt, count);

    private static string NormalizeSlug(string value)
    {
        var normalized = value.Trim().ToLowerInvariant().Replace('đ', 'd').Normalize(NormalizationForm.FormD);
        var ascii = new string(normalized.Where(c => CharUnicodeInfo.GetUnicodeCategory(c) != UnicodeCategory.NonSpacingMark).ToArray());
        return Regex.Replace(ascii, "[^a-z0-9]+", "-").Trim('-');
    }
}

public sealed class CategoryRequest
{
    public bool FashionCatalog { get; init; }
    [Required, StringLength(150)] public string Name { get; init; } = string.Empty;
    [StringLength(150)] public string? Slug { get; init; }
    [StringLength(4000)] public string? Description { get; init; }
    [Range(1, int.MaxValue)] public int? ParentCategoryId { get; init; }
    public bool IsActive { get; init; } = true;
}

public sealed record CategoryResponse(int Id, string Name, string Slug, string? Description,
    int? ParentCategoryId, bool? IsActive, DateTime? CreatedAt, int ProductCount);
