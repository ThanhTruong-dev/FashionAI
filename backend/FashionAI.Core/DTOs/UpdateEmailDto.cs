using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs;

public sealed class UpdateEmailDto
{
    [Required]
    [EmailAddress]
    [StringLength(254)]
    public string NewEmail { get; init; } = string.Empty;

    [Required]
    public string Password { get; init; } = string.Empty;
}
