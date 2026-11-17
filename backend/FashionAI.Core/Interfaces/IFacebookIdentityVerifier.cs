namespace FashionAI.Core.Interfaces;

public interface IFacebookIdentityVerifier
{
    Task<FacebookIdentity?> VerifyAccessTokenAsync(string accessToken, CancellationToken cancellationToken);
}

public sealed record FacebookIdentity(string Subject, string? Email, string? Name, string? AvatarUrl);
