using System.IdentityModel.Tokens.Jwt;
using System.Security.Cryptography;
using System.Security.Claims;
using System.Text;
using System.Text.RegularExpressions;
using FashionAI.Core.DTOs;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using Google.Apis.Auth;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.IdentityModel.Tokens;

namespace FashionAI.Infrastructure.Services;

public sealed class AuthService : IAuthService
{
    private readonly IAuthRepository authRepository;
    private readonly IAccountManagementRepository accountRepository;
    private readonly IFacebookIdentityVerifier facebookIdentityVerifier;
    private readonly IConfiguration configuration;

    [ActivatorUtilitiesConstructor]
    public AuthService(
        IAuthRepository authRepository,
        IAccountManagementRepository accountRepository,
        IFacebookIdentityVerifier facebookIdentityVerifier,
        IConfiguration configuration)
    {
        this.authRepository = authRepository;
        this.accountRepository = accountRepository;
        this.facebookIdentityVerifier = facebookIdentityVerifier;
        this.configuration = configuration;
    }

    public AuthService(IAuthRepository authRepository, IAccountManagementRepository accountRepository, IConfiguration configuration)
        : this(authRepository, accountRepository, UnconfiguredFacebookIdentityVerifier.Instance, configuration)
    {
    }

    private static readonly TimeSpan AccessTokenLifetime = TimeSpan.FromMinutes(15);

    public async Task<LoginResult> LoginAsync(LoginRequest request, LoginSessionContext sessionContext, CancellationToken cancellationToken)
    {
        var user = await authRepository.FindByEmailAsync(request.Email.Trim(), cancellationToken);
        var passwordMatches = false;
        if (user is not null)
        {
            try
            {
                passwordMatches = BCrypt.Net.BCrypt.Verify(request.Password, user.PasswordHash);
            }
            catch (Exception)
            {
                passwordMatches = false;
            }
        }

        if (user is null || !passwordMatches)
        {
            return new LoginResult(401, null, "Email hoặc mật khẩu không chính xác.");
        }

        return await IssueSessionAsync(user, sessionContext, cancellationToken, request.RememberMe);
    }

    public async Task<LoginResult> CreateSessionAsync(Guid userId, LoginSessionContext sessionContext, CancellationToken cancellationToken)
    {
        var user = await authRepository.FindByPublicIdAsync(userId, cancellationToken);
        return user is null ? new LoginResult(404, null, "Không tìm thấy tài khoản.")
            : await IssueSessionAsync(user, sessionContext, cancellationToken);
    }

    private async Task<LoginResult> IssueSessionAsync(AuthUser user, LoginSessionContext sessionContext, CancellationToken cancellationToken, bool rememberMe = false)
    {
        if (!string.Equals(user.Status, "active", StringComparison.OrdinalIgnoreCase))
        {
            return new LoginResult(403, null, "Tài khoản hiện không được phép đăng nhập.");
        }

        var credentials = GetSigningCredentials();
        var now = DateTime.UtcNow;
        var session = new UserSession
        {
            SessionId = Guid.NewGuid(),
            UserId = user.Id,
            DeviceName = sessionContext.DeviceName,
            Browser = sessionContext.Browser,
            OperatingSystem = sessionContext.OperatingSystem,
            Location = sessionContext.Location,
            IpAddress = sessionContext.IpAddress,
            CreatedAt = now,
            LastActiveAt = now,
            ExpiresAt = now.Add(rememberMe ? TimeSpan.FromDays(30) : TimeSpan.FromDays(1))
        };
        await accountRepository.CreateSessionAsync(session, cancellationToken);
        return SuccessfulLogin(user, session, now, credentials, "Đăng nhập thành công.");
    }

    public async Task<LoginResult> LoginWithGoogleAsync(GoogleLoginRequest request, LoginSessionContext sessionContext, CancellationToken cancellationToken)
    {
        var clientId = configuration["Auth:GoogleClientId"] ?? configuration["Google:ClientId"];
        if (string.IsNullOrWhiteSpace(clientId))
        {
            throw new InvalidOperationException("Auth:GoogleClientId must be configured.");
        }

        GoogleJsonWebSignature.Payload googleUser;
        try
        {
            googleUser = await GoogleJsonWebSignature.ValidateAsync(request.IdToken,
                new GoogleJsonWebSignature.ValidationSettings { Audience = new[] { clientId } });
        }
        catch (InvalidJwtException)
        {
            return new LoginResult(401, null, "Không thể xác minh tài khoản Google. Vui lòng thử lại.");
        }

        if (!googleUser.EmailVerified || string.IsNullOrWhiteSpace(googleUser.Email))
        {
            return new LoginResult(401, null, "Google chưa xác minh địa chỉ email này.");
        }

        var email = googleUser.Email.Trim().ToLowerInvariant();
        if (string.IsNullOrWhiteSpace(googleUser.Subject))
        {
            return new LoginResult(401, null, "Google không trả về mã tài khoản hợp lệ.");
        }

        var emailIsAuthoritative = email.EndsWith("@gmail.com", StringComparison.OrdinalIgnoreCase) ||
            !string.IsNullOrWhiteSpace(googleUser.HostedDomain);
        var user = await authRepository.FindByGoogleSubjectAsync(googleUser.Subject, cancellationToken);
        if (user is null)
        {
            var existingEmailUser = await authRepository.FindByEmailAsync(email, cancellationToken);
            if (existingEmailUser is not null)
            {
                if (!string.Equals(existingEmailUser.Status, "active", StringComparison.OrdinalIgnoreCase))
                {
                    return new LoginResult(403, null, "Tài khoản hiện không được phép đăng nhập.");
                }

                if (!emailIsAuthoritative)
                {
                    return new LoginResult(409, null, "Email này đã có tài khoản. Hãy đăng nhập bằng mật khẩu để bảo vệ tài khoản hiện tại.");
                }

                if (!await authRepository.LinkGoogleSubjectAsync(email, googleUser.Subject, cancellationToken))
                {
                    return new LoginResult(409, null, "Không thể liên kết tài khoản Google này với tài khoản FashionAI.");
                }

                user = await authRepository.FindByGoogleSubjectAsync(googleUser.Subject, cancellationToken);
            }
            else
            {
                var role = await authRepository.FindRoleByCodeAsync("Shopper", cancellationToken);
                if (role is null)
                {
                    return new LoginResult(500, null, "Hệ thống chưa sẵn sàng tạo tài khoản.");
                }

                var usernameBase = Regex.Replace(email.Split('@')[0].ToLowerInvariant(), "[^a-z0-9_.]", "");
                usernameBase = usernameBase.Length < 3 ? "googleuser" : usernameBase[..Math.Min(usernameBase.Length, 38)];
                var username = $"{usernameBase}-{Guid.NewGuid():N}"[..Math.Min(usernameBase.Length + 9, 50)];
                for (var attempt = 0; attempt < 3 && await authRepository.UsernameExistsAsync(username, cancellationToken); attempt++)
                {
                    username = $"{usernameBase}-{Guid.NewGuid():N}"[..Math.Min(usernameBase.Length + 9, 50)];
                }

                var now = DateTime.UtcNow;
                var newUser = new User
                {
                    Username = username,
                    Email = email,
                    GoogleSubject = googleUser.Subject,
                    PasswordHash = BCrypt.Net.BCrypt.HashPassword(Convert.ToBase64String(RandomNumberGenerator.GetBytes(48))),
                    Status = "active",
                    IsEmailVerified = emailIsAuthoritative,
                    CreatedAt = now
                };
                var displayName = string.IsNullOrWhiteSpace(googleUser.Name) ? email.Split('@')[0] : googleUser.Name.Trim();
                displayName = displayName[..Math.Min(displayName.Length, 100)];
                var created = await authRepository.CreateAccountAsync(newUser,
                    new UserProfile { DisplayName = displayName, AvatarUrl = googleUser.Picture }, role.Id, false, cancellationToken);
                user = created
                    ? new AuthUser(newUser.Id, newUser.PublicId, newUser.Email, newUser.PasswordHash, newUser.Status,
                        displayName, googleUser.Picture, "Shopper")
                    : await authRepository.FindByGoogleSubjectAsync(googleUser.Subject, cancellationToken);
            }
        }

        if (user is null)
        {
            return new LoginResult(409, null, "Không thể tạo hoặc liên kết tài khoản FashionAI. Vui lòng thử lại.");
        }

        if (!string.Equals(user.Status, "active", StringComparison.OrdinalIgnoreCase))
        {
            return new LoginResult(403, null, "Tài khoản hiện không được phép đăng nhập.");
        }

        return await IssueSessionAsync(user, sessionContext, cancellationToken, false);
    }

    public async Task<LoginResult> LoginWithFacebookAsync(FacebookLoginRequest request, LoginSessionContext sessionContext, CancellationToken cancellationToken)
    {
        FacebookIdentity? identity;
        try
        {
            identity = await facebookIdentityVerifier.VerifyAccessTokenAsync(request.AccessToken, cancellationToken);
        }
        catch (HttpRequestException)
        {
            return new LoginResult(503, null, "Facebook đang tạm thời không phản hồi. Vui lòng thử lại sau.");
        }
        catch (OperationCanceledException) when (!cancellationToken.IsCancellationRequested)
        {
            return new LoginResult(503, null, "Xác minh Facebook đã quá thời gian chờ. Vui lòng thử lại.");
        }
        catch (InvalidOperationException)
        {
            return new LoginResult(503, null, "Facebook Login chưa được cấu hình ở máy chủ. Hãy cấu hình Facebook App ID và App Secret rồi thử lại.");
        }

        if (identity is null || string.IsNullOrWhiteSpace(identity.Subject))
            return new LoginResult(401, null, "Không thể xác minh tài khoản Facebook. Vui lòng thử lại.");

        var user = await authRepository.FindByFacebookSubjectAsync(identity.Subject, cancellationToken);
        if (user is null)
        {
            // This Meta app does not have the email permission. The verified
            // Facebook subject is the stable identity, so never block login
            // when Meta omits an email. Keep a private internal address for
            // the required database field.
            var email = $"facebook_{identity.Subject}@accounts.fashionai.local";

            if (await authRepository.EmailExistsAsync(email, cancellationToken))
                return new LoginResult(409, null, "Email này đã có tài khoản FashionAI. Hãy đăng nhập bằng phương thức hiện tại của tài khoản.");

            var role = await authRepository.FindRoleByCodeAsync("Shopper", cancellationToken);
            if (role is null)
                return new LoginResult(500, null, "Hệ thống chưa sẵn sàng tạo tài khoản.");

            var usernameBase = Regex.Replace($"facebook_{identity.Subject}".ToLowerInvariant(), "[^a-z0-9_.]", "");
            usernameBase = usernameBase[..Math.Min(usernameBase.Length, 38)];
            var username = usernameBase;
            for (var attempt = 0; attempt < 3 && await authRepository.UsernameExistsAsync(username, cancellationToken); attempt++)
                username = $"{usernameBase}_{Guid.NewGuid():N}"[..Math.Min(usernameBase.Length + 9, 50)];

            var newUser = new User
            {
                Username = username,
                Email = email,
                FacebookSubject = identity.Subject,
                PasswordHash = BCrypt.Net.BCrypt.HashPassword(Convert.ToBase64String(RandomNumberGenerator.GetBytes(48))),
                Status = "active",
                IsEmailVerified = false,
                CreatedAt = DateTime.UtcNow
            };
            var displayName = string.IsNullOrWhiteSpace(identity.Name) ? $"Facebook {identity.Subject}" : identity.Name.Trim();
            displayName = displayName[..Math.Min(displayName.Length, 100)];
            var created = await authRepository.CreateAccountAsync(newUser,
                new UserProfile { DisplayName = displayName, AvatarUrl = identity.AvatarUrl }, role.Id, false, cancellationToken);
            user = created
                ? new AuthUser(newUser.Id, newUser.PublicId, newUser.Email, newUser.PasswordHash, newUser.Status,
                    displayName, identity.AvatarUrl, "Shopper")
                : await authRepository.FindByFacebookSubjectAsync(identity.Subject, cancellationToken);
        }

        if (user is null)
            return new LoginResult(409, null, "Không thể tạo tài khoản FashionAI với Facebook này. Vui lòng đăng nhập lại.");
        if (!string.Equals(user.Status, "active", StringComparison.OrdinalIgnoreCase))
            return new LoginResult(403, null, "Tài khoản hiện không được phép đăng nhập.");

        return await IssueSessionAsync(user, sessionContext, cancellationToken, false);
    }

    public async Task<LoginResult> RefreshAsync(RefreshRequest request, CancellationToken cancellationToken)
    {
        var rejected = new LoginResult(401, null, "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.");
        if (string.IsNullOrWhiteSpace(request.RefreshToken) || request.RefreshToken.Length > 8192)
        {
            return rejected;
        }

        var credentials = GetSigningCredentials();
        ClaimsPrincipal principal;
        try
        {
            var handler = new JwtSecurityTokenHandler { MapInboundClaims = false };
            principal = handler.ValidateToken(request.RefreshToken, new TokenValidationParameters
            {
                ValidateIssuerSigningKey = true,
                IssuerSigningKey = credentials.Key,
                RequireSignedTokens = true,
                ValidAlgorithms = [SecurityAlgorithms.HmacSha256],
                ValidateIssuer = true,
                ValidIssuer = configuration["Auth:Issuer"] ?? "FashionAI",
                ValidateAudience = true,
                ValidAudience = configuration["Auth:Audience"] ?? "FashionAI.Client",
                RequireExpirationTime = true,
                ValidateLifetime = true,
                ClockSkew = TimeSpan.Zero
            }, out _);
        }
        catch (Exception exception) when (exception is SecurityTokenException or ArgumentException)
        {
            return rejected;
        }

        if (principal.FindFirst("token_type")?.Value != "refresh"
            || !Guid.TryParse(principal.FindFirst("UserId")?.Value, out var publicUserId)
            || !Guid.TryParse(principal.FindFirst("SessionId")?.Value, out var sessionId)
            || !int.TryParse(principal.FindFirst("user_id")?.Value, out var accountId))
        {
            return rejected;
        }

        // Identity and role are read again so changed account details never come from stale JWT claims.
        var user = await authRepository.FindByPublicIdAsync(publicUserId, cancellationToken);
        if (user is null || user.Id != accountId || !string.Equals(user.Status, "active", StringComparison.OrdinalIgnoreCase))
        {
            return rejected;
        }

        var previousSession = await accountRepository.GetSessionAsync(user.Id, sessionId, cancellationToken);
        var now = DateTime.UtcNow;
        if (previousSession is null || previousSession.RevokedAt.HasValue || previousSession.ExpiresAt <= now)
        {
            return rejected;
        }

        var replacement = new UserSession
        {
            SessionId = Guid.NewGuid(),
            UserId = user.Id,
            DeviceName = previousSession.DeviceName,
            Browser = previousSession.Browser,
            OperatingSystem = previousSession.OperatingSystem,
            Location = previousSession.Location,
            IpAddress = previousSession.IpAddress,
            CreatedAt = previousSession.CreatedAt,
            LastActiveAt = now,
            // Refresh cannot extend the original one-day or thirty-day login deadline.
            ExpiresAt = previousSession.ExpiresAt
        };
        if (!await accountRepository.RotateSessionAsync(sessionId, replacement, now, cancellationToken))
        {
            return rejected;
        }

        return SuccessfulLogin(user, replacement, now, credentials, "Đã gia hạn phiên đăng nhập.");
    }

    public async Task<bool> LogoutAsync(RefreshRequest request, CancellationToken cancellationToken)
    {
        if (string.IsNullOrWhiteSpace(request.RefreshToken) || request.RefreshToken.Length > 8192)
            return false;

        ClaimsPrincipal principal;
        try
        {
            var credentials = GetSigningCredentials();
            var handler = new JwtSecurityTokenHandler { MapInboundClaims = false };
            principal = handler.ValidateToken(request.RefreshToken, new TokenValidationParameters
            {
                ValidateIssuerSigningKey = true,
                IssuerSigningKey = credentials.Key,
                RequireSignedTokens = true,
                ValidAlgorithms = [SecurityAlgorithms.HmacSha256],
                ValidateIssuer = true,
                ValidIssuer = configuration["Auth:Issuer"] ?? "FashionAI",
                ValidateAudience = true,
                ValidAudience = configuration["Auth:Audience"] ?? "FashionAI.Client",
                RequireExpirationTime = true,
                ValidateLifetime = true,
                ClockSkew = TimeSpan.Zero
            }, out _);
        }
        catch (Exception exception) when (exception is SecurityTokenException or ArgumentException)
        {
            return false;
        }

        if (principal.FindFirst("token_type")?.Value != "refresh" ||
            !Guid.TryParse(principal.FindFirst("UserId")?.Value, out var publicUserId) ||
            !Guid.TryParse(principal.FindFirst("SessionId")?.Value, out var sessionId) ||
            !int.TryParse(principal.FindFirst("user_id")?.Value, out var accountId))
            return false;

        var user = await authRepository.FindByPublicIdAsync(publicUserId, cancellationToken);
        if (user is null || user.Id != accountId || !string.Equals(user.Status, "active", StringComparison.OrdinalIgnoreCase))
            return false;

        return await accountRepository.RevokeSessionAsync(user.Id, sessionId, DateTime.UtcNow, cancellationToken);
    }

    private SigningCredentials GetSigningCredentials()
    {
        var secret = configuration["Auth:JwtSecret"];
        if (string.IsNullOrWhiteSpace(secret))
        {
            secret = configuration["Jwt:SigningKey"];
        }
        if (string.IsNullOrWhiteSpace(secret) || Encoding.UTF8.GetByteCount(secret) < 32)
        {
            throw new InvalidOperationException("Auth:JwtSecret must be configured with at least 32 bytes.");
        }

        return new SigningCredentials(new SymmetricSecurityKey(Encoding.UTF8.GetBytes(secret)), SecurityAlgorithms.HmacSha256);
    }

    private LoginResult SuccessfulLogin(AuthUser user, UserSession session, DateTime now, SigningCredentials credentials, string message)
    {
        var issuer = configuration["Auth:Issuer"] ?? "FashionAI";
        var audience = configuration["Auth:Audience"] ?? "FashionAI.Client";
        // SQL datetime2 materializes without Kind; all stored session timestamps are UTC.
        var sessionExpiresAt = DateTime.SpecifyKind(session.ExpiresAt, DateTimeKind.Utc);
        var accessExpiresAt = now.Add(AccessTokenLifetime);
        if (accessExpiresAt > sessionExpiresAt) accessExpiresAt = sessionExpiresAt;
        var claims = new[]
        {
            new Claim("UserId", user.PublicId.ToString()),
            new Claim("user_id", user.Id.ToString()),
            new Claim(ClaimTypes.NameIdentifier, user.Id.ToString()),
            new Claim("Email", user.Email),
            new Claim("Role", user.Role),
            new Claim(ClaimTypes.Role, user.Role),
            new Claim("role", user.Role),
            new Claim("token_type", "access"),
            new Claim("SessionId", session.SessionId.ToString()),
            new Claim(JwtRegisteredClaimNames.Sub, user.PublicId.ToString()),
            new Claim(JwtRegisteredClaimNames.Name, user.FullName)
        };
        var accessToken = CreateToken(issuer, audience, claims, now, accessExpiresAt, credentials);
        var refreshClaims = claims.Where(claim => claim.Type != "token_type").Append(new Claim("token_type", "refresh"));
        var refreshToken = CreateToken(issuer, audience, refreshClaims, now, sessionExpiresAt, credentials);
        var tokenHandler = new JwtSecurityTokenHandler();
        return new LoginResult(200, new LoginResponse
        {
            AccessToken = tokenHandler.WriteToken(accessToken),
            RefreshToken = tokenHandler.WriteToken(refreshToken),
            ExpiresIn = (int)(accessExpiresAt - now).TotalSeconds,
            UserId = user.PublicId,
            AccountId = user.Id,
            FullName = user.FullName,
            Email = user.Email,
            AvatarUrl = user.AvatarUrl,
            Role = user.Role,
            Message = message
        }, message);
    }

    public async Task<RegisterResult> RegisterAsync(RegisterRequest request, CancellationToken cancellationToken)
    {
        var roleCode = request.Role.Trim().ToLowerInvariant() switch
        {
            "customer" or "creator" => "Shopper",
            "merchant" => "Shopper",
            _ => null
        };

        if (roleCode is null)
        {
            return new RegisterResult(400, null, "Vai trò đăng ký không hợp lệ.",
                new Dictionary<string, string[]> { [nameof(request.Role)] = ["Chỉ hỗ trợ Customer, Creator hoặc Merchant."] });
        }

        if (!request.AcceptTerms)
        {
            return new RegisterResult(400, null, "Bạn cần đồng ý với điều khoản để đăng ký.",
                new Dictionary<string, string[]> { [nameof(request.AcceptTerms)] = ["Bạn cần đồng ý với điều khoản sử dụng và chính sách quyền riêng tư."] });
        }

        var email = request.Email.Trim().ToLowerInvariant();
        var username = request.Username.Trim().ToLowerInvariant();
        if (await authRepository.EmailExistsAsync(email, cancellationToken))
        {
            return new RegisterResult(409, null, "Email này đã được sử dụng.",
                new Dictionary<string, string[]> { [nameof(request.Email)] = ["Email này đã được đăng ký."] });
        }

        if (await authRepository.UsernameExistsAsync(username, cancellationToken))
        {
            return new RegisterResult(409, null, "Tên người dùng này đã được sử dụng.",
                new Dictionary<string, string[]> { [nameof(request.Username)] = ["Tên người dùng này đã được đăng ký."] });
        }

        var role = await authRepository.FindRoleByCodeAsync(roleCode, cancellationToken);
        if (role is null)
        {
            return new RegisterResult(500, null, "Hệ thống chưa sẵn sàng nhận đăng ký. Vui lòng thử lại sau.");
        }

        var displayName = request.DisplayName.Trim();
        var user = new User
        {
            PublicId = Guid.NewGuid(),
            Username = username,
            Email = email,
            PasswordHash = BCrypt.Net.BCrypt.HashPassword(request.Password),
            Status = "active",
            CreatedAt = DateTime.UtcNow
        };
        var profile = new UserProfile { DisplayName = displayName };
        var created = await authRepository.CreateAccountAsync(user, profile, role.Id, roleCode == "Merchant", cancellationToken);
        if (!created)
        {
            return new RegisterResult(409, null, "Email hoặc tên người dùng vừa được đăng ký. Vui lòng kiểm tra lại.");
        }

        var message = roleCode == "Merchant"
            ? "Đăng ký thành công. Hồ sơ Merchant đang chờ bổ sung thông tin và xác minh."
            : "Đăng ký tài khoản thành công.";
        var response = new RegisterResponse
        {
            UserId = user.PublicId,
            DisplayName = displayName,
            Username = username,
            Email = email,
            Role = roleCode,
            AccountStatus = user.Status,
            Message = message
        };

        return new RegisterResult(201, response, message);
    }

    private static JwtSecurityToken CreateToken(
        string issuer,
        string audience,
        IEnumerable<Claim> claims,
        DateTime issuedAt,
        DateTime expiresAt,
        SigningCredentials credentials) =>
        new(issuer, audience, claims.Append(new Claim(JwtRegisteredClaimNames.Jti, Guid.NewGuid().ToString())), issuedAt, expiresAt, credentials);

    private sealed class UnconfiguredFacebookIdentityVerifier : IFacebookIdentityVerifier
    {
        public static readonly UnconfiguredFacebookIdentityVerifier Instance = new();

        public Task<FacebookIdentity?> VerifyAccessTokenAsync(string accessToken, CancellationToken cancellationToken) =>
            throw new InvalidOperationException("Facebook identity verifier is not configured.");
    }
}
