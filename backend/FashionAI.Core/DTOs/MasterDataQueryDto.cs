using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs;

public sealed class MasterDataQueryDto
{
    [RegularExpression("^(StyleTag|Occasion|ProductCategory)$")]
    public string? GroupType { get; init; }

    [StringLength(200)]
    public string? Keyword { get; init; }

    public bool? IsActive { get; init; }

    [Range(1, int.MaxValue)]
    public int PageNumber { get; init; } = 1;

    [Range(1, 100)]
    public int PageSize { get; init; } = 25;
}
