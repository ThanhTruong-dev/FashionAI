using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs;

public sealed class LoginRequest
{
    [Required]
    [EmailAddress]
    [StringLength(254)]
    public string Email { get; init; } = string.Empty;

    [Required]
    [StringLength(256, MinimumLength = 1)]
    public string Password { get; init; } = string.Empty;

    public bool RememberMe { get; init; }
}
