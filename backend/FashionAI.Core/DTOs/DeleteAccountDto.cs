using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs;

public sealed class DeleteAccountDto
{
    [Required]
    public string Password { get; init; } = string.Empty;

    [Required]
    public string Confirmation { get; init; } = string.Empty;
}
