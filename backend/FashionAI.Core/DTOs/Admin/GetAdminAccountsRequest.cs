using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs.Admin;

public sealed class GetAdminAccountsRequest : IValidatableObject
{
    [StringLength(254)]
    public string? Search { get; init; }

    [StringLength(32)]
    public string? Role { get; init; }

    [StringLength(32)]
    public string? UserStatus { get; init; }

    [StringLength(32)]
    public string? MerchantStatus { get; init; }

    [Range(1, int.MaxValue)]
    public int Page { get; init; } = 1;

    [Range(1, 100)]
    public int PageSize { get; init; } = 20;

    public IEnumerable<ValidationResult> Validate(ValidationContext validationContext)
    {
        if (!string.IsNullOrWhiteSpace(Role) &&
            !new[] { "Shopper", "Merchant", "Admin", "SuperAdmin" }.Contains(Role, StringComparer.OrdinalIgnoreCase))
            yield return new ValidationResult("Role must be Shopper, Merchant, Admin, or SuperAdmin.", [nameof(Role)]);

        if (!string.IsNullOrWhiteSpace(UserStatus) &&
            !new[] { "active", "locked" }.Contains(UserStatus, StringComparer.OrdinalIgnoreCase))
            yield return new ValidationResult("UserStatus must be active or locked.", [nameof(UserStatus)]);

        if (!string.IsNullOrWhiteSpace(MerchantStatus) &&
            !new[] { "pending", "verified", "needs_more_info", "rejected" }.Contains(MerchantStatus, StringComparer.OrdinalIgnoreCase))
            yield return new ValidationResult("MerchantStatus must be pending, verified, needs_more_info, or rejected.", [nameof(MerchantStatus)]);
    }
}
