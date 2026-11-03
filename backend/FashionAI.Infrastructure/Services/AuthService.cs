using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Security.Cryptography;
using System.Text;
using FashionAI.Core.DTOs;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Identity;
using Microsoft.Extensions.Configuration;

namespace FashionAI.Infrastructure.Services;

public sealed class AuthService(
    IAuthRepository authRepository,
    IConfiguration configuration,
    IPasswordHasher<User> passwordHasher) : IAuthService
{
    private static readonly TimeSpan AccessTokenLifetime = TimeSpan.FromMinutes(15);

    public async Task<LoginResult> LoginAsync(LoginRequest request, CancellationToken cancellationToken)
    {
        var email = request.Email.Trim();
        var user = await authRepository.FindByEmailAsync(email, cancellationToken);
        if (user is null || passwordHasher.VerifyHashedPassword(user, user.PasswordHash, request.Password) == PasswordVerificationResult.Failed)
        {
            return new LoginResult(StatusCodes.Status401Unauthorized, null, "Email hoặc mật khẩu không chính xác.");
        }

        if (!user.IsActive)
        {
            return new LoginResult(StatusCodes.Status403Forbidden, null, "Tài khoản hiện không được phép đăng nhập.");
        }

        var secret = configuration["Auth:JwtSecret"];
        if (string.IsNullOrWhiteSpace(secret) || Encoding.UTF8.GetByteCount(secret) < 32)
        {
            throw new InvalidOperationException("Auth:JwtSecret must be configured with at least 32 bytes.");
        }

        var issuer = configuration["Auth:Issuer"] ?? "FashionAI";
        var audience = configuration["Auth:Audience"] ?? "FashionAI.Client";
        var now = DateTime.UtcNow;
        var signingKey = new Microsoft.IdentityModel.Tokens.SymmetricSecurityKey(Encoding.UTF8.GetBytes(secret));
        var credentials = new Microsoft.IdentityModel.Tokens.SigningCredentials(
            signingKey,
            Microsoft.IdentityModel.Tokens.SecurityAlgorithms.HmacSha256);
        var claims = new[]
        {
            new Claim(JwtRegisteredClaimNames.Sub, user.PublicId.ToString()),
            new Claim(JwtRegisteredClaimNames.Email, user.Email),
            new Claim(JwtRegisteredClaimNames.Name, user.FullName),
            new Claim(ClaimTypes.Role, user.Role)
        };
        var accessToken = new JwtSecurityToken(issuer, audience, claims, now, now.Add(AccessTokenLifetime), credentials);
        var refreshLifetime = request.RememberMe ? TimeSpan.FromDays(30) : TimeSpan.FromDays(1);
        var refreshClaims = claims.Append(new Claim("token_type", "refresh"));
        var refreshToken = new JwtSecurityToken(issuer, audience, refreshClaims, now, now.Add(refreshLifetime), credentials);

        return new LoginResult(StatusCodes.Status200OK, new LoginResponse
        {
            AccessToken = new JwtSecurityTokenHandler().WriteToken(accessToken),
            RefreshToken = new JwtSecurityTokenHandler().WriteToken(refreshToken),
            ExpiresIn = (int)AccessTokenLifetime.TotalSeconds,
            UserId = user.PublicId,
            FullName = user.FullName,
            Email = user.Email,
            AvatarUrl = user.AvatarUrl,
            Role = user.Role,
            Message = "Đăng nhập thành công."
        }, "Đăng nhập thành công.");
    }
}
