using FashionAI.Core.DTOs;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;

namespace FashionAI.Infrastructure.Services;

public sealed class AccountManagementService(IAccountManagementRepository repository) : IAccountManagementService
{
    public async Task<AccountOperationResult<UserProfileDto>> GetProfileAsync(Guid userId, CancellationToken cancellationToken)
    {
        var user = await repository.FindUserByPublicIdAsync(userId, cancellationToken);
        if (user is null)
        {
            return Failure<UserProfileDto>(404, "Không tìm thấy tài khoản.");
        }

        var profile = await repository.FindProfileByUserIdAsync(user.Id, cancellationToken);
        return Success(ToProfileDto(user, profile), "Đã tải thông tin tài khoản.");
    }

    public async Task<AccountOperationResult<UserProfileDto>> UpdateProfileAsync(Guid userId, UpdateProfileDto request, CancellationToken cancellationToken)
    {
        var user = await repository.FindUserByPublicIdAsync(userId, cancellationToken);
        if (user is null)
        {
            return Failure<UserProfileDto>(404, "Không tìm thấy tài khoản.");
        }

        var username = request.Username.Trim().ToLowerInvariant();
        if (await repository.UsernameExistsAsync(username, user.Id, cancellationToken))
        {
            return Failure<UserProfileDto>(409, "Tên người dùng này đã được sử dụng.", nameof(request.Username), "Tên người dùng này đã được đăng ký.");
        }

        var avatarUrl = string.IsNullOrWhiteSpace(request.AvatarUrl) ? null : request.AvatarUrl.Trim();
        if (avatarUrl is not null && !avatarUrl.StartsWith("/uploads/") && !avatarUrl.StartsWith("data:image/") && (!Uri.TryCreate(avatarUrl, UriKind.Absolute, out var uri) || uri.Scheme is not ("http" or "https")))
        {
            return Failure<UserProfileDto>(400, "Đường dẫn ảnh đại diện không hợp lệ.", nameof(request.AvatarUrl), "Chỉ hỗ trợ URL bắt đầu bằng http, https hoặc đường dẫn nội bộ /uploads/.");
        }

        var profile = await GetOrCreateProfileAsync(user.Id, request.DisplayName.Trim(), cancellationToken);
        profile.DisplayName = request.DisplayName.Trim();
        profile.AvatarUrl = avatarUrl;
        profile.Bio = string.IsNullOrWhiteSpace(request.Bio) ? null : request.Bio.Trim();
        user.Username = username;
        await repository.SaveChangesAsync(cancellationToken);
        return Success(ToProfileDto(user, profile), "Đã cập nhật hồ sơ cá nhân.");
    }

    public async Task<AccountOperationResult<UserProfileDto>> UpdateEmailAsync(Guid userId, UpdateEmailDto request, CancellationToken cancellationToken)
    {
        var user = await repository.FindUserByPublicIdAsync(userId, cancellationToken);
        if (user is null)
        {
            return Failure<UserProfileDto>(404, "Không tìm thấy tài khoản.");
        }

        if (!PasswordMatches(request.Password, user.PasswordHash))
        {
            return Failure<UserProfileDto>(400, "Mật khẩu hiện tại không chính xác.", nameof(request.Password), "Vui lòng nhập đúng mật khẩu hiện tại.");
        }

        var email = request.NewEmail.Trim().ToLowerInvariant();
        if (string.Equals(email, user.Email, StringComparison.OrdinalIgnoreCase))
        {
            return Failure<UserProfileDto>(400, "Email mới phải khác email hiện tại.", nameof(request.NewEmail), "Hãy nhập một địa chỉ email khác.");
        }

        if (await repository.EmailExistsAsync(email, user.Id, cancellationToken))
        {
            return Failure<UserProfileDto>(409, "Email này đã được sử dụng.", nameof(request.NewEmail), "Email này đã được đăng ký.");
        }

        user.Email = email;
        user.IsEmailVerified = false;
        await repository.SaveChangesAsync(cancellationToken);
        var profile = await repository.FindProfileByUserIdAsync(user.Id, cancellationToken);
        return Success(ToProfileDto(user, profile), "Đã đổi email. Email mới chưa được xác minh.");
    }

    public async Task<AccountOperationResult<UserProfileDto>> UpdatePrivacyAsync(Guid userId, UpdatePrivacySettingsDto request, CancellationToken cancellationToken)
    {
        var user = await repository.FindUserByPublicIdAsync(userId, cancellationToken);
        if (user is null)
        {
            return Failure<UserProfileDto>(404, "Không tìm thấy tài khoản.");
        }

        var profile = await GetOrCreateProfileAsync(user.Id, user.Email, cancellationToken);
        profile.IsProfilePublic = request.IsProfilePublic;
        profile.ReceiveWeeklyStyleEmails = request.ReceiveWeeklyStyleEmails;
        await repository.SaveChangesAsync(cancellationToken);
        return Success(ToProfileDto(user, profile), "Đã cập nhật quyền riêng tư.");
    }

    public async Task<AccountOperationResult<bool>> ChangePasswordAsync(Guid userId, ChangePasswordDto request, CancellationToken cancellationToken)
    {
        var user = await repository.FindUserByPublicIdAsync(userId, cancellationToken);
        if (user is null)
        {
            return Failure<bool>(404, "Không tìm thấy tài khoản.");
        }

        if (!PasswordMatches(request.CurrentPassword, user.PasswordHash))
        {
            return Failure<bool>(400, "Mật khẩu hiện tại không chính xác.", nameof(request.CurrentPassword), "Vui lòng nhập đúng mật khẩu hiện tại.");
        }

        if (string.Equals(request.CurrentPassword, request.NewPassword, StringComparison.Ordinal))
        {
            return Failure<bool>(400, "Mật khẩu mới phải khác mật khẩu hiện tại.", nameof(request.NewPassword), "Hãy chọn mật khẩu khác.");
        }

        user.PasswordHash = BCrypt.Net.BCrypt.HashPassword(request.NewPassword);
        user.LastPasswordChangedAt = DateTime.UtcNow;
        await repository.SaveChangesAsync(cancellationToken);
        return Success(true, "Đã đổi mật khẩu.");
    }

    public async Task<AccountOperationResult<AccountSecurityDto>> GetSecurityAsync(Guid userId, Guid sessionId, CancellationToken cancellationToken)
    {
        var user = await repository.FindUserByPublicIdAsync(userId, cancellationToken);
        if (user is null)
        {
            return Failure<AccountSecurityDto>(404, "Không tìm thấy tài khoản.");
        }

        var session = await repository.GetSessionAsync(user.Id, sessionId, cancellationToken);
        if (session is null || session.ExpiresAt <= DateTime.UtcNow)
        {
            return Failure<AccountSecurityDto>(401, "Phiên đăng nhập hiện tại không còn hoạt động.");
        }

        return Success(new AccountSecurityDto
        {
            LastPasswordChangedAt = user.LastPasswordChangedAt,
            CurrentSessionId = session.SessionId,
            CurrentDevice = session.DeviceName,
            CurrentBrowser = session.Browser,
            CurrentOperatingSystem = session.OperatingSystem,
            CurrentLocation = session.Location,
            LastLoginAt = session.CreatedAt
        }, "Đã tải thông tin bảo mật.");
    }

    public async Task<AccountOperationResult<IReadOnlyList<LoginSessionDto>>> GetSessionsAsync(Guid userId, Guid sessionId, CancellationToken cancellationToken)
    {
        var user = await repository.FindUserByPublicIdAsync(userId, cancellationToken);
        if (user is null)
        {
            return Failure<IReadOnlyList<LoginSessionDto>>(404, "Không tìm thấy tài khoản.");
        }

        var sessions = await repository.GetActiveSessionsAsync(user.Id, cancellationToken);
        var response = sessions.Select(session => new LoginSessionDto
        {
            SessionId = session.SessionId,
            DeviceName = session.DeviceName,
            Browser = session.Browser,
            OperatingSystem = session.OperatingSystem,
            Location = session.Location,
            IpAddress = session.IpAddress,
            LastActiveAt = session.LastActiveAt,
            IsCurrentSession = session.SessionId == sessionId
        }).ToArray();
        return Success<IReadOnlyList<LoginSessionDto>>(response, "Đã tải danh sách phiên đăng nhập.");
    }

    public async Task<AccountOperationResult<int>> LogoutOtherSessionsAsync(Guid userId, Guid sessionId, CancellationToken cancellationToken)
    {
        var user = await repository.FindUserByPublicIdAsync(userId, cancellationToken);
        if (user is null)
        {
            return Failure<int>(404, "Không tìm thấy tài khoản.");
        }

        var revokedCount = await repository.RevokeOtherSessionsAsync(user.Id, sessionId, DateTime.UtcNow, cancellationToken);
        return Success(revokedCount, "Đã đăng xuất các phiên khác.");
    }

    public async Task<AccountOperationResult<DataExportResponseDto>> RequestDataExportAsync(Guid userId, RequestDataExportDto request, CancellationToken cancellationToken)
    {
        var user = await repository.FindUserByPublicIdAsync(userId, cancellationToken);
        if (user is null)
        {
            return Failure<DataExportResponseDto>(404, "Không tìm thấy tài khoản.");
        }

        if (!PasswordMatches(request.Password, user.PasswordHash))
        {
            return Failure<DataExportResponseDto>(400, "Mật khẩu không chính xác.", nameof(request.Password), "Vui lòng xác thực bằng mật khẩu tài khoản.");
        }

        var exportRequest = new DataExportRequest { UserId = user.Id, RequestedAt = DateTime.UtcNow, Status = "requested" };
        await repository.AddDataExportRequestAsync(exportRequest, cancellationToken);
        var response = new DataExportResponseDto
        {
            RequestId = exportRequest.RequestId,
            Status = exportRequest.Status,
            RequestedAt = exportRequest.RequestedAt,
            DownloadUrl = null
        };
        return new AccountOperationResult<DataExportResponseDto>(202, response, "Đã ghi nhận yêu cầu xuất dữ liệu. Tệp chưa sẵn sàng để tải xuống.");
    }

    public async Task<AccountOperationResult<DeleteAccountResponseDto>> RequestDeletionAsync(Guid userId, DeleteAccountDto request, CancellationToken cancellationToken)
    {
        var user = await repository.FindUserByPublicIdAsync(userId, cancellationToken);
        if (user is null)
        {
            return Failure<DeleteAccountResponseDto>(404, "Không tìm thấy tài khoản.");
        }

        if (!PasswordMatches(request.Password, user.PasswordHash))
        {
            return Failure<DeleteAccountResponseDto>(400, "Mật khẩu không chính xác.", nameof(request.Password), "Vui lòng xác thực bằng mật khẩu tài khoản.");
        }

        if (!string.Equals(request.Confirmation, "DELETE", StringComparison.Ordinal))
        {
            return Failure<DeleteAccountResponseDto>(400, "Nội dung xác nhận chưa chính xác.", nameof(request.Confirmation), "Nhập DELETE để xác nhận yêu cầu.");
        }

        var deletionRequest = new AccountDeletionRequest { UserId = user.Id, RequestedAt = DateTime.UtcNow, Status = "requested" };
        await repository.AddDeletionRequestAsync(deletionRequest, cancellationToken);
        return new AccountOperationResult<DeleteAccountResponseDto>(202, new DeleteAccountResponseDto
        {
            Message = "Đã ghi nhận yêu cầu xóa tài khoản để xử lý. Tài khoản chưa bị xóa.",
            IsDeletionRequested = true,
            ScheduledDeletionAt = null
        }, "Đã gửi yêu cầu xóa tài khoản.");
    }

    private async Task<UserProfile> GetOrCreateProfileAsync(int userId, string displayName, CancellationToken cancellationToken)
    {
        var profile = await repository.FindProfileByUserIdAsync(userId, cancellationToken);
        if (profile is not null)
        {
            return profile;
        }

        profile = new UserProfile { UserId = userId, DisplayName = displayName, IsProfilePublic = true };
        await repository.AddProfileAsync(profile, cancellationToken);
        return profile;
    }

    private static UserProfileDto ToProfileDto(User user, UserProfile? profile) => new()
    {
        UserId = user.PublicId,
        AccountId = user.Id,
        AvatarUrl = profile?.AvatarUrl,
        DisplayName = profile?.DisplayName ?? user.Email,
        Username = user.Username,
        Bio = profile?.Bio,
        Email = user.Email,
        IsEmailVerified = user.IsEmailVerified,
        IsProfilePublic = profile?.IsProfilePublic ?? true,
        ReceiveWeeklyStyleEmails = profile?.ReceiveWeeklyStyleEmails ?? false
    };

    private static bool PasswordMatches(string password, string passwordHash)
    {
        try
        {
            return BCrypt.Net.BCrypt.Verify(password, passwordHash);
        }
        catch (Exception)
        {
            return false;
        }
    }

    private static AccountOperationResult<T> Success<T>(T data, string message) => new(200, data, message);

    private static AccountOperationResult<T> Failure<T>(int statusCode, string message, string? field = null, string? error = null) =>
        new(statusCode, default, message, field is null || error is null ? null : new Dictionary<string, string[]> { [field] = [error] });
}
