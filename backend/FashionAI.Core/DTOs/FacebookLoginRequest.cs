using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs;

public sealed class FacebookLoginRequest
{
    [Required]
    [StringLength(8192, MinimumLength = 30)]
    public string AccessToken { get; init; } = string.Empty;
}
