using FashionAI.Core.DTOs.Auth;

namespace FashionAI.Core.Abstractions;

public interface IPasswordResetService
{
    Task<ForgotPasswordResponse> ForgotPasswordAsync(string email, CancellationToken cancellationToken);
    Task<ResetPasswordResponse?> ResetPasswordAsync(string token, string newPassword, CancellationToken cancellationToken);
}

public interface IPasswordResetEmailSender
{
    Task SendAsync(string email, string token, DateTime expiresAt, CancellationToken cancellationToken);
}

public interface IPasswordResetEmailQueue
{
    bool TryEnqueue(PasswordResetEmailJob job);
}

public sealed record PasswordResetEmailJob(int? ResetTokenId, string? Email, string? Token, DateTime ExpiresAt);

public sealed class PasswordResetValidationException(string message) : Exception(message);

public sealed class PasswordResetEmailQueueUnavailableException : Exception
{
}
