using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs;

public sealed class UpdateProfileDto
{
    [StringLength(2048)]
    public string? AvatarUrl { get; init; }

    [Required]
    [StringLength(150, MinimumLength = 2)]
    public string DisplayName { get; init; } = string.Empty;

    [Required]
    [StringLength(50, MinimumLength = 3)]
    [RegularExpression("^[a-zA-Z0-9._-]+$")]
    public string Username { get; init; } = string.Empty;

    [StringLength(160)]
    public string? Bio { get; init; }
}
