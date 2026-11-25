using System.Data;
using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Services;

public sealed class CategoryService(AppDbContext db) : ICategoryService
{
    public async Task<CategoryListResponse> ListAsync(
        string? search,
        bool? isActive,
        int? parentCategoryId,
        int page,
        int pageSize,
        CancellationToken cancellationToken = default)
    {
        var query = db.ProductCategories.AsNoTracking();
        if (!string.IsNullOrWhiteSpace(search))
        {
            var trimmed = search.Trim();
            query = query.Where(c => c.Name.Contains(trimmed));
        }
        if (isActive.HasValue) query = query.Where(c => c.IsActive == isActive.Value);
        if (parentCategoryId.HasValue) query = query.Where(c => c.ParentId == parentCategoryId.Value);

        var total = await query.CountAsync(cancellationToken);
        var items = await query
            .OrderBy(c => c.Name)
            .ThenBy(c => c.Id)
            .Skip((int)Math.Min((long)(page - 1) * pageSize, int.MaxValue))
            .Take(pageSize)
            .Select(c => new CategoryResponse(
                c.Id,
                c.Name,
                c.Code,
                c.Description,
                c.ParentId,
                c.IsActive,
                c.CreatedAt,
                db.Products.Count(p => p.CategoryId == c.Id)))
            .ToListAsync(cancellationToken);

        return new CategoryListResponse(items, total, page, pageSize);
    }

    public Task<CategoryResponse?> GetByIdAsync(int id, CancellationToken cancellationToken = default) =>
        db.ProductCategories
            .AsNoTracking()
            .Where(c => c.Id == id)
            .Select(c => new CategoryResponse(
                c.Id,
                c.Name,
                c.Code,
                c.Description,
                c.ParentId,
                c.IsActive,
                c.CreatedAt,
                db.Products.Count(p => p.CategoryId == c.Id)))
            .SingleOrDefaultAsync(cancellationToken);

    public async Task<CategoryOperationResult<CategoryResponse>> CreateAsync(
        CategoryRequest request,
        CancellationToken cancellationToken = default)
    {
        var slug = BuildSlug(request);
        var validationError = await ValidateAsync(request, slug, null, cancellationToken);
        if (validationError is not null)
        {
            return new CategoryOperationResult<CategoryResponse>(validationError.Value.StatusCode, null, validationError.Value.Message);
        }

        var category = new ProductCategory { CreatedAt = DateTime.UtcNow, UpdatedAt = DateTime.UtcNow };
        Apply(category, request, slug);
        db.ProductCategories.Add(category);

        var saveError = await SaveAsync(cancellationToken);
        if (saveError is not null)
        {
            return new CategoryOperationResult<CategoryResponse>(saveError.Value.StatusCode, null, saveError.Value.Message);
        }

        return new CategoryOperationResult<CategoryResponse>(201, ToResponse(category, 0));
    }

    public async Task<CategoryOperationResult<CategoryResponse>> UpdateAsync(
        int id,
        CategoryRequest request,
        CancellationToken cancellationToken = default)
    {
        // Serialize hierarchy edits so concurrent requests cannot introduce a cycle.
        await using var transaction = await db.Database.BeginTransactionAsync(IsolationLevel.Serializable, cancellationToken);
        var category = await db.ProductCategories.FindAsync([id], cancellationToken);
        if (category is null)
        {
            return new CategoryOperationResult<CategoryResponse>(404);
        }

        var slug = BuildSlug(request);
        var validationError = await ValidateAsync(request, slug, id, cancellationToken);
        if (validationError is not null)
        {
            return new CategoryOperationResult<CategoryResponse>(validationError.Value.StatusCode, null, validationError.Value.Message);
        }

        Apply(category, request, slug);
        var saveError = await SaveAsync(cancellationToken);
        if (saveError is not null)
        {
            return new CategoryOperationResult<CategoryResponse>(saveError.Value.StatusCode, null, saveError.Value.Message);
        }

        await transaction.CommitAsync(cancellationToken);
        var count = await db.Products.CountAsync(p => p.CategoryId == id, cancellationToken);
        return new CategoryOperationResult<CategoryResponse>(200, ToResponse(category, count));
    }

    public async Task<CategoryOperationResult<object?>> DeleteAsync(
        int id,
        CancellationToken cancellationToken = default)
    {
        var category = await db.ProductCategories.FindAsync([id], cancellationToken);
        if (category is null)
        {
            return new CategoryOperationResult<object?>(404);
        }

        if (await db.ProductCategories.AnyAsync(c => c.ParentId == id, cancellationToken)
            || await db.Products.AnyAsync(p => p.CategoryId == id, cancellationToken))
        {
            return new CategoryOperationResult<object?>(409, null, "Không thể xóa danh mục có danh mục con hoặc sản phẩm.");
        }

        db.ProductCategories.Remove(category);
        var saveError = await SaveAsync(cancellationToken);
        if (saveError is not null)
        {
            return new CategoryOperationResult<object?>(saveError.Value.StatusCode, null, saveError.Value.Message);
        }

        return new CategoryOperationResult<object?>(204);
    }

    private async Task<(int StatusCode, string Message)?> ValidateAsync(
        CategoryRequest request,
        string slug,
        int? id,
        CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(request.Name) || slug.Length is 0 or > 150)
        {
            return (400, "Tên và slug hợp lệ là bắt buộc; slug tối đa 150 ký tự.");
        }

        if (await db.ProductCategories.AnyAsync(c => c.Code == slug && c.Id != id, ct))
        {
            return (409, "Slug danh mục đã tồn tại.");
        }

        var visited = new HashSet<int>();
        var parentId = request.ParentCategoryId;
        while (parentId.HasValue)
        {
            if (parentId == id || !visited.Add(parentId.Value))
            {
                return (400, "Quan hệ danh mục cha–con không được tạo vòng lặp.");
            }

            var parent = await db.ProductCategories.AsNoTracking().SingleOrDefaultAsync(c => c.Id == parentId.Value, ct);
            if (parent is null)
            {
                return (400, "Danh mục cha không tồn tại.");
            }

            parentId = parent.ParentId;
        }

        return null;
    }

    private async Task<(int StatusCode, string Message)?> SaveAsync(CancellationToken ct)
    {
        try
        {
            await db.SaveChangesAsync(ct);
            return null;
        }
        catch (DbUpdateException ex) when (ex.InnerException is SqlException { Number: 2601 or 2627 })
        {
            return (409, "Slug danh mục đã tồn tại.");
        }
        catch (DbUpdateException ex) when (ex.InnerException is SqlException { Number: 547 })
        {
            return (409, "Danh mục đang được sử dụng hoặc danh mục cha không còn tồn tại.");
        }
    }

    private static string BuildSlug(CategoryRequest request)
    {
        var slug = NormalizeSlug(string.IsNullOrWhiteSpace(request.Slug) ? request.Name : request.Slug);
        if (request.FashionCatalog && !slug.StartsWith("fashion-", StringComparison.Ordinal))
        {
            slug = "fashion-" + slug;
        }
        return slug;
    }

    private static void Apply(ProductCategory category, CategoryRequest request, string slug)
    {
        category.Name = request.Name.Trim();
        category.Code = slug;
        category.Description = request.Description?.Trim();
        category.ParentId = request.ParentCategoryId;
        category.IsActive = request.IsActive;
        category.UpdatedAt = DateTime.UtcNow;
    }

    private static CategoryResponse ToResponse(ProductCategory c, int count) =>
        new(c.Id, c.Name, c.Code, c.Description, c.ParentId, c.IsActive, c.CreatedAt, count);

    private static string NormalizeSlug(string value)
    {
        var normalized = value.Trim().ToLowerInvariant().Replace('đ', 'd').Normalize(NormalizationForm.FormD);
        var ascii = new string(normalized.Where(c => CharUnicodeInfo.GetUnicodeCategory(c) != UnicodeCategory.NonSpacingMark).ToArray());
        return Regex.Replace(ascii, "[^a-z0-9]+", "-").Trim('-');
    }
}
