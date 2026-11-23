using FashionAI.Core.DTOs.Auth;

namespace FashionAI.Core.Abstractions;

public interface IRegistrationOtpEmailSender
{
    Task SendRegistrationOtpAsync(string email, string otp, DateTime expiresAt, CancellationToken cancellationToken);
}

public interface IRegistrationEmailOtpService
{
    Task<RegistrationOtpResult<SendRegistrationOtpResponse>> SendOtpAsync(
        SendRegistrationOtpRequest request,
        CancellationToken cancellationToken);

    RegistrationOtpResult<VerifyRegistrationOtpResponse> VerifyOtp(VerifyRegistrationOtpRequest request);

    RegistrationOtpConsumeResult ConsumeVerification(string email, string? verificationToken, string? emailOtp);
}

public sealed record RegistrationOtpResult<T>(
    int StatusCode,
    T? Data,
    string Message,
    Dictionary<string, string[]>? Errors = null);

public sealed record RegistrationOtpConsumeResult(bool Success, string? ErrorMessage = null);
