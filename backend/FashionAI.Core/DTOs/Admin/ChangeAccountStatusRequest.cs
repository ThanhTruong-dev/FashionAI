using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs.Admin;

public sealed class ChangeAccountStatusRequest
{
    [Required]
    [RegularExpression("^(lock|unlock)$", ErrorMessage = "Action must be lock or unlock.")]
    public string Action { get; init; } = string.Empty;

    [Required]
    [StringLength(2000, MinimumLength = 3)]
    public string Reason { get; init; } = string.Empty;

    public bool Confirmed { get; init; }
}

public sealed class AdminModerationActionResponse
{
    public int ActionId { get; init; }
    public int AdminUserId { get; init; }
    public int TargetUserId { get; init; }
    public int? MerchantId { get; init; }
    public string Action { get; init; } = string.Empty;
    public string? Reason { get; init; }
    public string PreviousStatus { get; init; } = string.Empty;
    public string CurrentStatus { get; init; } = string.Empty;
    public DateTime CreatedAt { get; init; }
}
