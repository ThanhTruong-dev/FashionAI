using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs;

public sealed class GoogleLoginRequest
{
    [Required]
    [StringLength(8192, MinimumLength = 100)]
    public string IdToken { get; init; } = string.Empty;
}
