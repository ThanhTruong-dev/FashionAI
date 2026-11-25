using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.Interfaces;

public sealed class CategoryRequest
{
    public bool FashionCatalog { get; init; }
    [Required, StringLength(150)] public string Name { get; init; } = string.Empty;
    [StringLength(150)] public string? Slug { get; init; }
    [StringLength(4000)] public string? Description { get; init; }
    [Range(1, int.MaxValue)] public int? ParentCategoryId { get; init; }
    public bool IsActive { get; init; } = true;
}

public sealed record CategoryResponse(
    int Id,
    string Name,
    string Slug,
    string? Description,
    int? ParentCategoryId,
    bool? IsActive,
    DateTime? CreatedAt,
    int ProductCount);

public sealed record CategoryListResponse(
    IReadOnlyList<CategoryResponse> Items,
    int Total,
    int Page,
    int PageSize);

public sealed record CategoryOperationResult<T>(
    int StatusCode,
    T? Data = default,
    string? ErrorMessage = null)
{
    public bool IsSuccess => StatusCode is >= 200 and < 300;
}

public interface ICategoryService
{
    Task<CategoryListResponse> ListAsync(
        string? search,
        bool? isActive,
        int? parentCategoryId,
        int page,
        int pageSize,
        CancellationToken cancellationToken = default);

    Task<CategoryResponse?> GetByIdAsync(int id, CancellationToken cancellationToken = default);

    Task<CategoryOperationResult<CategoryResponse>> CreateAsync(
        CategoryRequest request,
        CancellationToken cancellationToken = default);

    Task<CategoryOperationResult<CategoryResponse>> UpdateAsync(
        int id,
        CategoryRequest request,
        CancellationToken cancellationToken = default);

    Task<CategoryOperationResult<object?>> DeleteAsync(
        int id,
        CancellationToken cancellationToken = default);
}
