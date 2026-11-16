using System.IdentityModel.Tokens.Jwt;
using FashionAI.Core.DTOs.Auth;
using FashionAI.Core.Interfaces;
using Microsoft.Extensions.Configuration;
using Microsoft.IdentityModel.Protocols;
using Microsoft.IdentityModel.Protocols.OpenIdConnect;
using Microsoft.IdentityModel.Tokens;

namespace FashionAI.Infrastructure.Services;

public sealed class GoogleIdentityVerifier(IConfiguration configuration) : IGoogleIdentityVerifier
{
    private static readonly ConfigurationManager<OpenIdConnectConfiguration> Metadata = new(
        "https://accounts.google.com/.well-known/openid-configuration", new OpenIdConnectConfigurationRetriever());

    public async Task<GoogleIdentity> VerifyAsync(string credential, CancellationToken cancellationToken)
    {
        var clientId = configuration["Auth:GoogleClientId"] ?? configuration["Google:ClientId"];
        if (string.IsNullOrWhiteSpace(clientId))
            throw new OnboardingException(503, "Đăng nhập Google chưa được cấu hình trên máy chủ.");
        OpenIdConnectConfiguration metadata;
        try { metadata = await Metadata.GetConfigurationAsync(cancellationToken); }
        catch (Exception error) when (error is not OperationCanceledException)
        { throw new OnboardingException(503, "Chưa thể kết nối Google để xác minh tài khoản. Vui lòng thử lại."); }

        var handler = new JwtSecurityTokenHandler { MapInboundClaims = false };
        try
        {
            var identity = handler.ValidateToken(credential, new TokenValidationParameters
            {
                ValidateIssuer = true,
                ValidIssuers = ["https://accounts.google.com", "accounts.google.com"],
                ValidateAudience = true, ValidAudience = clientId,
                ValidateLifetime = true, RequireExpirationTime = true,
                RequireSignedTokens = true, ValidateIssuerSigningKey = true,
                IssuerSigningKeys = metadata.SigningKeys,
                ValidAlgorithms = [SecurityAlgorithms.RsaSha256], ClockSkew = TimeSpan.FromSeconds(30)
            }, out _);
            var subject = identity.FindFirst("sub")?.Value;
            var email = identity.FindFirst("email")?.Value;
            if (string.IsNullOrWhiteSpace(subject) || subject.Length > 255 || string.IsNullOrWhiteSpace(email)
                || email.Length > 254 || !bool.TryParse(identity.FindFirst("email_verified")?.Value, out var verified) || !verified)
                throw new OnboardingException(401, "Google chưa xác minh email tài khoản này.");
            return new GoogleIdentity(subject, email.Trim().ToLowerInvariant(), identity.FindFirst("name")?.Value ?? email,
                identity.FindFirst("picture")?.Value);
        }
        catch (SecurityTokenSignatureKeyNotFoundException)
        {
            Metadata.RequestRefresh();
            throw new OnboardingException(401, "Khóa xác minh Google vừa thay đổi. Vui lòng đăng nhập lại.");
        }
        catch (Exception error) when (error is SecurityTokenException or ArgumentException)
        { throw new OnboardingException(401, "Thông tin đăng nhập Google không hợp lệ hoặc đã hết hạn."); }
    }
}
