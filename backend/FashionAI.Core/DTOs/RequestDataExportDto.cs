using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs;

public sealed class RequestDataExportDto
{
    [Required]
    public string Password { get; init; } = string.Empty;
}
