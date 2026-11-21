using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs;

public sealed class RefreshRequest
{
    [Required]
    [StringLength(8192)]
    public string RefreshToken { get; init; } = string.Empty;
}
