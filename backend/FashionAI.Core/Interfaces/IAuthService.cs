using FashionAI.Core.DTOs;

namespace FashionAI.Core.Interfaces;

public interface IAuthService
{
    Task<LoginResult> LoginAsync(LoginRequest request, CancellationToken cancellationToken);
}

public sealed record LoginResult(int StatusCode, LoginResponse? Data, string Message);
