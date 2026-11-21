using FashionAI.Core.DTOs;

namespace FashionAI.Core.Interfaces;

public interface IAuthService
{
    Task<LoginResult> LoginAsync(LoginRequest request, LoginSessionContext sessionContext, CancellationToken cancellationToken);
    Task<LoginResult> RefreshAsync(RefreshRequest request, CancellationToken cancellationToken);
    Task<bool> LogoutAsync(RefreshRequest request, CancellationToken cancellationToken);
    Task<LoginResult> LoginWithGoogleAsync(GoogleLoginRequest request, LoginSessionContext sessionContext, CancellationToken cancellationToken);
    Task<LoginResult> LoginWithFacebookAsync(FacebookLoginRequest request, LoginSessionContext sessionContext, CancellationToken cancellationToken);
    Task<RegisterResult> RegisterAsync(RegisterRequest request, CancellationToken cancellationToken);
    Task<LoginResult> CreateSessionAsync(Guid userId, LoginSessionContext sessionContext, CancellationToken cancellationToken);
}

public sealed record LoginResult(int StatusCode, LoginResponse? Data, string Message);
public sealed record RegisterResult(int StatusCode, RegisterResponse? Data, string Message, IReadOnlyDictionary<string, string[]>? Errors = null);
