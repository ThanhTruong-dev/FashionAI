using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs.Auth;

public sealed class SendRegistrationOtpRequest
{
    [Required(ErrorMessage = "Vui lòng nhập địa chỉ email.")]
    [EmailAddress(ErrorMessage = "Địa chỉ email không đúng định dạng.")]
    [StringLength(254)]
    public string Email { get; init; } = string.Empty;

    [StringLength(50)]
    public string? Username { get; init; }
}

public sealed class SendRegistrationOtpResponse
{
    public string Email { get; init; } = string.Empty;
    public DateTime ExpiresAt { get; init; }
    public int ExpiresInSeconds { get; init; }
    public int ResendCooldownSeconds { get; init; }
    public string Message { get; init; } = string.Empty;
}

public sealed class VerifyRegistrationOtpRequest
{
    [Required(ErrorMessage = "Vui lòng nhập địa chỉ email.")]
    [EmailAddress(ErrorMessage = "Địa chỉ email không đúng định dạng.")]
    [StringLength(254)]
    public string Email { get; init; } = string.Empty;

    [Required(ErrorMessage = "Vui lòng nhập mã OTP gồm 6 chữ số.")]
    [RegularExpression(@"^\d{6}$", ErrorMessage = "Mã OTP phải gồm đúng 6 chữ số.")]
    public string Otp { get; init; } = string.Empty;
}

public sealed class VerifyRegistrationOtpResponse
{
    public string Email { get; init; } = string.Empty;
    public bool Verified { get; init; }
    public string VerificationToken { get; init; } = string.Empty;
    public DateTime ExpiresAt { get; init; }
    public string Message { get; init; } = string.Empty;
}
