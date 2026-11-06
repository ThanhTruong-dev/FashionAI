using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs.Admin;

public sealed class ModeratePostRequest
{
    [Required, StringLength(2000, MinimumLength = 1)]
    public string Reason { get; init; } = string.Empty;
}

public sealed class RestorePostRequest
{
}

public sealed class DeletePostRequest
{
    [Required, StringLength(2000, MinimumLength = 1)]
    public string Reason { get; init; } = string.Empty;
}
