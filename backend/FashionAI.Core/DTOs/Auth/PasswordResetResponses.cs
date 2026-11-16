namespace FashionAI.Core.DTOs.Auth;

public sealed class ForgotPasswordResponse
{
    public string Message { get; init; } = "If the email is registered, the reset request has been accepted. Check your inbox shortly, or try again later if no email arrives.";
}

public sealed class ResetPasswordResponse
{
    public bool Success { get; init; }
    public string Message { get; init; } = string.Empty;
    public DateTime ResetAt { get; init; }
}

public sealed class VerifyResetOtpResponse
{
    public string Token { get; init; } = string.Empty;
    public DateTime ExpiresAt { get; init; }
}
