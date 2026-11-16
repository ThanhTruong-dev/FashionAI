using System.Security.Cryptography;
using System.Text;
using System.Diagnostics;
using FashionAI.Core.Abstractions;
using FashionAI.Core.DTOs.Auth;
using FashionAI.Core.Entities;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Services;

public sealed class PasswordResetService(AppDbContext dbContext, IPasswordResetEmailSender emailSender) : IPasswordResetService
{
    private static readonly TimeSpan TokenLifetime = TimeSpan.FromMinutes(5);
    private static readonly TimeSpan MinimumForgotPasswordDuration = TimeSpan.FromMilliseconds(250);
    private static readonly TimeSpan AccountRequestWindow = TimeSpan.FromHours(1);
    private const int MaximumAccountRequestsPerWindow = 5;
    private const string GenericForgotPasswordMessage = "If the email is registered, the reset request has been accepted. Check your inbox shortly, or try again later if no email arrives.";

    public async Task<ForgotPasswordResponse> ForgotPasswordAsync(string email, CancellationToken cancellationToken)
    {
        var startedAt = Stopwatch.GetTimestamp();
        var normalizedEmail = email.Trim().ToLowerInvariant();
        var now = DateTime.UtcNow;
        var token = CreateOtp();
        var tokenHash = HashToken(token);
        var expiresAt = now.Add(TokenLifetime);
        PasswordResetEmailJob? emailJob = null;

        await using (var transaction = await dbContext.Database.BeginTransactionAsync(System.Data.IsolationLevel.Serializable, cancellationToken))
        {
            var user = await dbContext.Users.FirstOrDefaultAsync(
                account => account.Email == normalizedEmail && account.Status == "active",
                cancellationToken);

            if (user is null)
                throw new PasswordResetValidationException("Email này chưa có tài khoản FashionAI. Hãy đăng ký tài khoản trước khi lấy lại mật khẩu.");

            if (user is not null)
            {
                var requestWindowStart = now - AccountRequestWindow;
                var requestsInWindow = await dbContext.PasswordResetTokens.CountAsync(
                    reset => reset.UserId == user.Id && reset.ExpiresAt > requestWindowStart + TokenLifetime,
                    cancellationToken);
                var hasReachedAccountLimit = requestsInWindow >= MaximumAccountRequestsPerWindow;

                if (!hasReachedAccountLimit)
                {
                    await dbContext.PasswordResetTokens
                        .Where(reset => reset.UserId == user.Id && reset.UsedAt == null)
                        .ExecuteUpdateAsync(update => update.SetProperty(reset => reset.UsedAt, now), cancellationToken);

                    var resetToken = new PasswordResetToken
                    {
                        UserId = user.Id,
                        TokenHash = tokenHash,
                        ExpiresAt = expiresAt
                    };
                    dbContext.PasswordResetTokens.Add(resetToken);
                    await dbContext.SaveChangesAsync(cancellationToken);
                    emailJob = new PasswordResetEmailJob(resetToken.Id, user.Email, token, expiresAt);
                }
            }

            await transaction.CommitAsync(cancellationToken);
        }

        if (emailJob is not null)
        {
            try
            {
                await emailSender.SendAsync(emailJob.Email!, emailJob.Token!, emailJob.ExpiresAt, cancellationToken);
            }
            catch
            {
                await dbContext.PasswordResetTokens
                    .Where(reset => reset.Id == emailJob.ResetTokenId && reset.UsedAt == null)
                    .ExecuteUpdateAsync(update => update.SetProperty(reset => reset.UsedAt, DateTime.UtcNow), cancellationToken);
                throw;
            }
        }

        var elapsed = Stopwatch.GetElapsedTime(startedAt);
        if (elapsed < MinimumForgotPasswordDuration)
            await Task.Delay(MinimumForgotPasswordDuration - elapsed, cancellationToken);

        return new ForgotPasswordResponse { Message = GenericForgotPasswordMessage };
    }

    public async Task<VerifyResetOtpResponse?> VerifyOtpAsync(string email, string otp, CancellationToken cancellationToken)
    {
        var normalizedEmail = email.Trim().ToLowerInvariant();
        var tokenHash = HashToken(otp.Trim());
        var now = DateTime.UtcNow;

        var token = await dbContext.PasswordResetTokens
            .AsNoTracking()
            .Where(reset => reset.TokenHash == tokenHash && reset.UsedAt == null && reset.ExpiresAt > now &&
                reset.User.Email == normalizedEmail && reset.User.Status == "active")
            .Select(reset => new { reset.ExpiresAt })
            .SingleOrDefaultAsync(cancellationToken);

        return token is null ? null : new VerifyResetOtpResponse
        {
            Token = otp.Trim(),
            ExpiresAt = token.ExpiresAt
        };
    }

    public async Task<ResetPasswordResponse?> ResetPasswordByOtpAsync(string email, string otp, string newPassword, CancellationToken cancellationToken)
    {
        var normalizedEmail = email.Trim().ToLowerInvariant();
        var tokenHash = HashToken(otp.Trim());
        var belongsToEmail = await dbContext.PasswordResetTokens
            .AsNoTracking()
            .AnyAsync(reset => reset.TokenHash == tokenHash && reset.UsedAt == null && reset.ExpiresAt > DateTime.UtcNow &&
                reset.User.Email == normalizedEmail && reset.User.Status == "active", cancellationToken);
        return belongsToEmail ? await ResetPasswordAsync(otp, newPassword, cancellationToken) : null;
    }

    public async Task<ResetPasswordResponse?> ResetPasswordAsync(string token, string newPassword, CancellationToken cancellationToken)
    {
        if (Encoding.UTF8.GetByteCount(newPassword) > 72)
            throw new PasswordResetValidationException("NewPassword must not exceed 72 UTF-8 bytes.");

        var tokenHash = HashToken(token);
        var now = DateTime.UtcNow;
        await using var transaction = await dbContext.Database.BeginTransactionAsync(cancellationToken);

        var resetToken = await dbContext.PasswordResetTokens
            .AsNoTracking()
            .Where(reset => reset.TokenHash == tokenHash && reset.UsedAt == null && reset.ExpiresAt > now)
            .Select(reset => new { reset.Id, reset.UserId })
            .SingleOrDefaultAsync(cancellationToken);
        if (resetToken is null) return null;

        var claimed = await dbContext.PasswordResetTokens
            .Where(reset => reset.Id == resetToken.Id && reset.TokenHash == tokenHash && reset.UsedAt == null && reset.ExpiresAt > now)
            .ExecuteUpdateAsync(update => update.SetProperty(reset => reset.UsedAt, now), cancellationToken);
        if (claimed != 1) return null;

        var user = await dbContext.Users.FirstOrDefaultAsync(account => account.Id == resetToken.UserId, cancellationToken);
        if (user is null) return null;

        user.PasswordHash = BCrypt.Net.BCrypt.HashPassword(newPassword);
        user.LastPasswordChangedAt = now;
        await dbContext.UserSessions.Where(session => session.UserId == user.Id && session.RevokedAt == null)
            .ExecuteUpdateAsync(update => update.SetProperty(session => session.RevokedAt, now), cancellationToken);
        await dbContext.PasswordResetTokens
            .Where(reset => reset.UserId == user.Id && reset.Id != resetToken.Id && reset.UsedAt == null)
            .ExecuteUpdateAsync(update => update.SetProperty(reset => reset.UsedAt, now), cancellationToken);
        await dbContext.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);

        return new ResetPasswordResponse
        {
            Success = true,
            Message = "Password reset successfully.",
            ResetAt = now
        };
    }

    private static string CreateOtp() => RandomNumberGenerator.GetInt32(100000, 1000000).ToString("D6");

    private static string HashToken(string token) =>
        Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(token)));
}
