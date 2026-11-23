using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs;

public sealed class RegisterRequest
{
    [Required]
    [StringLength(150, MinimumLength = 2)]
    public string DisplayName { get; init; } = string.Empty;

    [Required]
    [StringLength(50, MinimumLength = 3)]
    [RegularExpression("^[a-zA-Z0-9._-]+$", ErrorMessage = "Username chỉ được gồm chữ cái, chữ số, dấu chấm, gạch dưới hoặc gạch ngang.")]
    public string Username { get; init; } = string.Empty;

    [Required]
    [EmailAddress]
    [StringLength(254)]
    public string Email { get; init; } = string.Empty;

    [Required]
    [StringLength(128, MinimumLength = 8)]
    [RegularExpression("^(?=.*[a-z])(?=.*[A-Z])(?=.*\\d).+$", ErrorMessage = "Mật khẩu cần có chữ hoa, chữ thường và chữ số.")]
    public string Password { get; init; } = string.Empty;

    [Required]
    [Compare(nameof(Password), ErrorMessage = "Mật khẩu xác nhận không khớp.")]
    public string ConfirmPassword { get; init; } = string.Empty;

    [Required]
    public string Role { get; init; } = string.Empty;

    [Range(typeof(bool), "true", "true", ErrorMessage = "Bạn cần đồng ý với điều khoản sử dụng và chính sách quyền riêng tư.")]
    public bool AcceptTerms { get; init; }

    [StringLength(128)]
    public string? VerificationToken { get; init; }

    [StringLength(10)]
    public string? EmailOtp { get; init; }
}
