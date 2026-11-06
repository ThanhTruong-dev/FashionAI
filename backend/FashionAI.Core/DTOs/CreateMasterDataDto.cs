using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs;

public sealed class CreateMasterDataDto
{
    [Required]
    [RegularExpression("^(StyleTag|Occasion|ProductCategory)$", ErrorMessage = "GroupType phải là StyleTag, Occasion hoặc ProductCategory.")]
    public string GroupType { get; init; } = string.Empty;

    [Required]
    [StringLength(150, MinimumLength = 1)]
    public string DisplayName { get; init; } = string.Empty;

    [Required]
    [StringLength(100, MinimumLength = 1)]
    [RegularExpression("^[a-z0-9]+(?:-[a-z0-9]+)*$", ErrorMessage = "Code chỉ được gồm chữ thường, số và dấu gạch ngang.")]
    public string Code { get; init; } = string.Empty;

    [StringLength(2000)]
    public string? Description { get; init; }

    [Range(0, int.MaxValue)]
    public int DisplayOrder { get; init; }

    public bool IsActive { get; init; } = true;
}
