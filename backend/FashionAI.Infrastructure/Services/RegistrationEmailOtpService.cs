using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using FashionAI.Core.Abstractions;
using FashionAI.Core.DTOs.Auth;
using FashionAI.Core.Interfaces;

namespace FashionAI.Infrastructure.Services;

public sealed class RegistrationEmailOtpStore
{
    public static readonly TimeSpan OtpLifetime = TimeSpan.FromMinutes(5);
    public static readonly TimeSpan VerificationTokenLifetime = TimeSpan.FromMinutes(15);
    public static readonly TimeSpan ResendCooldown = TimeSpan.FromSeconds(45);
    public static readonly TimeSpan RequestWindow = TimeSpan.FromHours(1);
    public const int MaxRequestsPerWindow = 5;
    public const int MaxFailedAttempts = 5;

    private sealed class EmailOtpState
    {
        public object Sync { get; } = new();
        public List<DateTime> SentHistory { get; } = [];
        public DateTime? LastSentAt { get; set; }
        public byte[]? OtpHash { get; set; }
        public DateTime? OtpExpiresAt { get; set; }
        public int FailedAttempts { get; set; }
        public byte[]? VerificationTokenHash { get; set; }
        public DateTime? VerificationTokenExpiresAt { get; set; }
    }

    private readonly ConcurrentDictionary<string, EmailOtpState> _entries = new(StringComparer.Ordinal);
    private int _cleanupCounter;

    public (bool Allowed, int WaitSeconds, string? ErrorMessage, string? Otp, DateTime ExpiresAt) IssueOtp(string normalizedEmail)
    {
        MaybePrune();
        var now = DateTime.UtcNow;
        var state = _entries.GetOrAdd(normalizedEmail, _ => new EmailOtpState());

        lock (state.Sync)
        {
            state.SentHistory.RemoveAll(sentAt => now - sentAt > RequestWindow);

            if (state.LastSentAt.HasValue)
            {
                var elapsed = now - state.LastSentAt.Value;
                if (elapsed < ResendCooldown)
                {
                    var wait = (int)Math.Ceiling((ResendCooldown - elapsed).TotalSeconds);
                    return (false, wait, $"Vui lòng chờ {wait} giây trước khi gửi lại mã OTP.", null, default);
                }
            }

            if (state.SentHistory.Count >= MaxRequestsPerWindow)
            {
                return (false, 60, "Bạn đã yêu cầu gửi mã OTP quá nhiều lần trong 1 giờ. Vui lòng thử lại sau.", null, default);
            }

            var otp = RandomNumberGenerator.GetInt32(100000, 1000000).ToString("D6");
            var expiresAt = now.Add(OtpLifetime);
            state.OtpHash = HashBytes(otp);
            state.OtpExpiresAt = expiresAt;
            state.FailedAttempts = 0;
            state.VerificationTokenHash = null;
            state.VerificationTokenExpiresAt = null;
            state.LastSentAt = now;
            state.SentHistory.Add(now);

            return (true, 0, null, otp, expiresAt);
        }
    }

    public void RollbackIssuedOtp(string normalizedEmail, DateTime expiresAt)
    {
        if (!_entries.TryGetValue(normalizedEmail, out var state)) return;
        lock (state.Sync)
        {
            if (state.OtpExpiresAt == expiresAt)
            {
                state.OtpHash = null;
                state.OtpExpiresAt = null;
                state.LastSentAt = null;
                if (state.SentHistory.Count > 0)
                    state.SentHistory.RemoveAt(state.SentHistory.Count - 1);
            }
        }
    }

    public (bool Success, string? ErrorMessage, string? VerificationToken, DateTime ExpiresAt) VerifyOtp(string normalizedEmail, string otp)
    {
        var now = DateTime.UtcNow;
        if (!_entries.TryGetValue(normalizedEmail, out var state))
            return (false, "Mã OTP không hợp lệ hoặc đã hết hạn. Vui lòng yêu cầu gửi mã mới.", null, default);

        lock (state.Sync)
        {
            if (state.OtpHash is null || !state.OtpExpiresAt.HasValue || state.OtpExpiresAt.Value <= now)
                return (false, "Mã OTP đã hết hạn hoặc không tồn tại. Vui lòng yêu cầu gửi mã mới.", null, default);

            if (state.FailedAttempts >= MaxFailedAttempts)
            {
                state.OtpHash = null;
                state.OtpExpiresAt = null;
                return (false, "Bạn đã nhập sai OTP quá nhiều lần. Vui lòng yêu cầu gửi mã OTP mới.", null, default);
            }

            var candidateHash = HashBytes(otp);
            if (!CryptographicOperations.FixedTimeEquals(candidateHash, state.OtpHash))
            {
                state.FailedAttempts++;
                var remaining = Math.Max(0, MaxFailedAttempts - state.FailedAttempts);
                if (remaining == 0)
                {
                    state.OtpHash = null;
                    state.OtpExpiresAt = null;
                    return (false, "Bạn đã nhập sai OTP quá 5 lần. Vui lòng yêu cầu gửi mã OTP mới.", null, default);
                }

                return (false, $"Mã OTP không chính xác. Bạn còn {remaining} lần thử.", null, default);
            }

            var token = Convert.ToHexString(RandomNumberGenerator.GetBytes(32)).ToLowerInvariant();
            var tokenExpiresAt = now.Add(VerificationTokenLifetime);
            state.OtpHash = null;
            state.OtpExpiresAt = null;
            state.FailedAttempts = 0;
            state.VerificationTokenHash = HashBytes(token);
            state.VerificationTokenExpiresAt = tokenExpiresAt;

            return (true, null, token, tokenExpiresAt);
        }
    }

    public RegistrationOtpConsumeResult Consume(string normalizedEmail, string? verificationToken, string? emailOtp)
    {
        var now = DateTime.UtcNow;
        if (!_entries.TryGetValue(normalizedEmail, out var state))
            return new RegistrationOtpConsumeResult(false, "Vui lòng xác minh email bằng mã OTP 6 số trước khi tạo tài khoản.");

        lock (state.Sync)
        {
            var trimmedToken = verificationToken?.Trim();
            if (!string.IsNullOrWhiteSpace(trimmedToken))
            {
                if (state.VerificationTokenHash is not null
                    && state.VerificationTokenExpiresAt.HasValue
                    && state.VerificationTokenExpiresAt.Value > now
                    && CryptographicOperations.FixedTimeEquals(HashBytes(trimmedToken), state.VerificationTokenHash))
                {
                    state.VerificationTokenHash = null;
                    state.VerificationTokenExpiresAt = null;
                    state.OtpHash = null;
                    state.OtpExpiresAt = null;
                    return new RegistrationOtpConsumeResult(true);
                }

                return new RegistrationOtpConsumeResult(false, "Phiên xác minh email đã hết hạn hoặc không hợp lệ. Vui lòng gửi lại mã OTP.");
            }

            var trimmedOtp = emailOtp?.Trim();
            if (!string.IsNullOrWhiteSpace(trimmedOtp))
            {
                if (state.OtpHash is null || !state.OtpExpiresAt.HasValue || state.OtpExpiresAt.Value <= now)
                    return new RegistrationOtpConsumeResult(false, "Mã OTP đã hết hạn hoặc không tồn tại. Vui lòng gửi lại mã OTP.");

                if (state.FailedAttempts >= MaxFailedAttempts)
                {
                    state.OtpHash = null;
                    state.OtpExpiresAt = null;
                    return new RegistrationOtpConsumeResult(false, "Bạn đã nhập sai OTP quá nhiều lần. Vui lòng gửi mã OTP mới.");
                }

                if (!CryptographicOperations.FixedTimeEquals(HashBytes(trimmedOtp), state.OtpHash))
                {
                    state.FailedAttempts++;
                    return new RegistrationOtpConsumeResult(false, "Mã OTP xác minh email không chính xác.");
                }

                state.OtpHash = null;
                state.OtpExpiresAt = null;
                state.FailedAttempts = 0;
                return new RegistrationOtpConsumeResult(true);
            }

            return new RegistrationOtpConsumeResult(false, "Vui lòng xác minh email bằng mã OTP 6 số trước khi tạo tài khoản.");
        }
    }

    private void MaybePrune()
    {
        if (Interlocked.Increment(ref _cleanupCounter) % 64 != 0) return;
        var now = DateTime.UtcNow;
        foreach (var pair in _entries)
        {
            var shouldRemove = false;
            lock (pair.Value.Sync)
            {
                pair.Value.SentHistory.RemoveAll(sentAt => now - sentAt > RequestWindow);
                var hasActiveOtp = pair.Value.OtpExpiresAt.HasValue && pair.Value.OtpExpiresAt.Value > now;
                var hasActiveToken = pair.Value.VerificationTokenExpiresAt.HasValue && pair.Value.VerificationTokenExpiresAt.Value > now;
                shouldRemove = !hasActiveOtp && !hasActiveToken && pair.Value.SentHistory.Count == 0;
            }
            if (shouldRemove) _entries.TryRemove(pair.Key, out _);
        }
    }

    private static byte[] HashBytes(string value) =>
        SHA256.HashData(Encoding.UTF8.GetBytes(value));
}

public sealed class RegistrationEmailOtpService(
    IAuthRepository authRepository,
    IRegistrationOtpEmailSender emailSender,
    RegistrationEmailOtpStore otpStore) : IRegistrationEmailOtpService
{
    public async Task<RegistrationOtpResult<SendRegistrationOtpResponse>> SendOtpAsync(
        SendRegistrationOtpRequest request,
        CancellationToken cancellationToken)
    {
        var email = request.Email.Trim().ToLowerInvariant();
        if (await authRepository.EmailExistsAsync(email, cancellationToken))
        {
            return new RegistrationOtpResult<SendRegistrationOtpResponse>(
                409,
                null,
                "Email này đã được đăng ký tài khoản FashionAI.",
                new Dictionary<string, string[]> { ["email"] = ["Email này đã được đăng ký."] });
        }

        if (!string.IsNullOrWhiteSpace(request.Username))
        {
            var username = request.Username.Trim().ToLowerInvariant();
            if (await authRepository.UsernameExistsAsync(username, cancellationToken))
            {
                return new RegistrationOtpResult<SendRegistrationOtpResponse>(
                    409,
                    null,
                    "Tên người dùng này đã được sử dụng.",
                    new Dictionary<string, string[]> { ["username"] = ["Tên người dùng này đã được đăng ký."] });
            }
        }

        var issued = otpStore.IssueOtp(email);
        if (!issued.Allowed || string.IsNullOrWhiteSpace(issued.Otp))
        {
            return new RegistrationOtpResult<SendRegistrationOtpResponse>(
                429,
                null,
                issued.ErrorMessage ?? "Vui lòng thử lại sau ít phút.");
        }

        try
        {
            await emailSender.SendRegistrationOtpAsync(email, issued.Otp, issued.ExpiresAt, cancellationToken);
        }
        catch
        {
            otpStore.RollbackIssuedOtp(email, issued.ExpiresAt);
            throw;
        }

        var response = new SendRegistrationOtpResponse
        {
            Email = email,
            ExpiresAt = issued.ExpiresAt,
            ExpiresInSeconds = (int)RegistrationEmailOtpStore.OtpLifetime.TotalSeconds,
            ResendCooldownSeconds = (int)RegistrationEmailOtpStore.ResendCooldown.TotalSeconds,
            Message = "Mã OTP 6 số đã được gửi tới email của bạn. Vui lòng kiểm tra hộp thư (kể cả thư rác)."
        };

        return new RegistrationOtpResult<SendRegistrationOtpResponse>(200, response, response.Message);
    }

    public RegistrationOtpResult<VerifyRegistrationOtpResponse> VerifyOtp(VerifyRegistrationOtpRequest request)
    {
        var email = request.Email.Trim().ToLowerInvariant();
        var otp = request.Otp.Trim();

        var verified = otpStore.VerifyOtp(email, otp);
        if (!verified.Success || string.IsNullOrWhiteSpace(verified.VerificationToken))
        {
            return new RegistrationOtpResult<VerifyRegistrationOtpResponse>(
                400,
                null,
                verified.ErrorMessage ?? "Mã OTP không hợp lệ hoặc đã hết hạn.",
                new Dictionary<string, string[]> { ["emailOtp"] = [verified.ErrorMessage ?? "Mã OTP không hợp lệ hoặc đã hết hạn."] });
        }

        var response = new VerifyRegistrationOtpResponse
        {
            Email = email,
            Verified = true,
            VerificationToken = verified.VerificationToken,
            ExpiresAt = verified.ExpiresAt,
            Message = "Xác minh email thành công."
        };
        return new RegistrationOtpResult<VerifyRegistrationOtpResponse>(200, response, response.Message);
    }

    public RegistrationOtpConsumeResult ConsumeVerification(string email, string? verificationToken, string? emailOtp) =>
        otpStore.Consume(email.Trim().ToLowerInvariant(), verificationToken, emailOtp);
}
