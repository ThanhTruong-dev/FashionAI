using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Text;
using FashionAI.Core.DTOs;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using Microsoft.Extensions.Configuration;
using Microsoft.IdentityModel.Tokens;

namespace FashionAI.Infrastructure.Services;

public sealed class AuthService(IAuthRepository authRepository, IAccountManagementRepository accountRepository, IConfiguration configuration) : IAuthService
{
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
            ExpiresAt = now.Add(request.RememberMe ? TimeSpan.FromDays(30) : TimeSpan.FromDays(1))
        };
        await accountRepository.CreateSessionAsync(session, cancellationToken);
        return SuccessfulLogin(user, session, now, credentials, "Đăng nhập thành công.");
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

    private SigningCredentials GetSigningCredentials()
    {
        var secret = configuration["Auth:JwtSecret"];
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
            "merchant" => "Merchant",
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
}
