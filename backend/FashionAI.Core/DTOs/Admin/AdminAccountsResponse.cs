using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs.Admin;

public sealed class AdminAccountsResponse
{
    public AdminAccountSummaryDto Summary { get; init; } = new();
    public List<AdminAccountListItemDto> Items { get; init; } = [];
    public int Page { get; init; }
    public int PageSize { get; init; }
    public int TotalCount { get; init; }
    public bool IsCurrentUserSuperAdmin { get; init; }
}

public sealed class CreateAdminAccountRequest
{
    [Required(ErrorMessage = "Vui lòng nhập tên hiển thị.")]
    [StringLength(150, MinimumLength = 2, ErrorMessage = "Tên hiển thị phải từ 2 đến 150 ký tự.")]
    public string DisplayName { get; init; } = string.Empty;

    [Required(ErrorMessage = "Vui lòng nhập tên đăng nhập.")]
    [StringLength(50, MinimumLength = 3, ErrorMessage = "Tên đăng nhập phải từ 3 đến 50 ký tự.")]
    [RegularExpression("^[a-zA-Z0-9._-]+$", ErrorMessage = "Tên đăng nhập chỉ được gồm chữ cái, số, dấu chấm, gạch dưới hoặc gạch ngang.")]
    public string Username { get; init; } = string.Empty;

    [Required(ErrorMessage = "Vui lòng nhập email.")]
    [EmailAddress(ErrorMessage = "Email không đúng định dạng.")]
    [StringLength(254)]
    public string Email { get; init; } = string.Empty;

    [Required(ErrorMessage = "Vui lòng nhập mật khẩu.")]
    [StringLength(128, MinimumLength = 8, ErrorMessage = "Mật khẩu phải có ít nhất 8 ký tự.")]
    [RegularExpression("^(?=.*[a-z])(?=.*[A-Z])(?=.*\\d).+$", ErrorMessage = "Mật khẩu cần có chữ hoa, chữ thường và chữ số.")]
    public string Password { get; init; } = string.Empty;
}

public sealed class AdminAccountSummaryDto
{
    public int TotalAccountsCount { get; init; }
    public int ShopperCount { get; init; }
    public int MerchantCount { get; init; }
    public int AdminCount { get; init; }
    public int PendingMerchantVerificationCount { get; init; }
    public int LockedAccountsCount { get; init; }
    public int LockedShopperCount { get; init; }
    public int LockedMerchantCount { get; init; }
}

public sealed class AdminAccountListItemDto
{
    public int UserId { get; init; }
    public string DisplayName { get; init; } = string.Empty;
    public string Email { get; init; } = string.Empty;
    public List<string> Roles { get; init; } = [];
    public string UserStatus { get; init; } = string.Empty;
    public DateTime CreatedAt { get; init; }
    public int? MerchantId { get; init; }
    public string? ShopName { get; init; }
    public string? MerchantStatus { get; init; }
}

public sealed class AdminAccountDetailsResponse
{
    public AdminAccountListItemDto Account { get; init; } = new();
    public MerchantVerificationDetailsDto? MerchantVerification { get; init; }
    public List<AdminModerationHistoryItemDto> RecentModerationActions { get; init; } = [];
}

public sealed class MerchantVerificationDetailsDto
{
    public int MerchantId { get; init; }
    public int OwnerUserId { get; init; }
    public string ShopName { get; init; } = string.Empty;
    public string? Description { get; init; }
    public string Status { get; init; } = string.Empty;
}

public sealed class AdminModerationHistoryItemDto
{
    public int ActionId { get; init; }
    public int AdminUserId { get; init; }
    public int? TargetUserId { get; init; }
    public int? MerchantId { get; init; }
    public string Action { get; init; } = string.Empty;
    public string? Reason { get; init; }
    public DateTime CreatedAt { get; init; }
}
