using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs.Auth;

public sealed class ForgotPasswordRequestDto
{
    [Required, EmailAddress, StringLength(254)]
    public string Email { get; init; } = string.Empty;
}

public sealed class ResetPasswordRequestDto
{
    [Required, EmailAddress, StringLength(254)]
    public string Email { get; init; } = string.Empty;
    [Required, RegularExpression("^\\d{6}$")]
    public string Otp { get; init; } = string.Empty;
    [Required, StringLength(72, MinimumLength = 8)]
    public string NewPassword { get; init; } = string.Empty;
}

public sealed class ForgotPasswordRequest
{
    [Required]
    [EmailAddress]
    [StringLength(254)]
    public string Email { get; init; } = string.Empty;
}

public sealed class ResetPasswordRequest
{
    [Required]
    [StringLength(512)]
    public string Token { get; init; } = string.Empty;

    [Required]
    [StringLength(72, MinimumLength = 8)]
    public string NewPassword { get; init; } = string.Empty;

    [Required]
    [StringLength(72)]
    [Compare(nameof(NewPassword))]
    public string ConfirmPassword { get; init; } = string.Empty;
}

public sealed class VerifyResetOtpRequest
{
    [Required]
    [EmailAddress]
    [StringLength(254)]
    public string Email { get; init; } = string.Empty;

    [Required]
    [RegularExpression("^\\d{6}$")]
    public string Otp { get; init; } = string.Empty;
}
