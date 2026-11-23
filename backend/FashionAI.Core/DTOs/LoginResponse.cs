namespace FashionAI.Core.DTOs;

public sealed class LoginResponse
{
    public string AccessToken { get; init; } = string.Empty;
    public string RefreshToken { get; init; } = string.Empty;
    public int ExpiresIn { get; init; }
    public Guid UserId { get; init; }
    public int AccountId { get; init; }
    public string FullName { get; init; } = string.Empty;
    public string Email { get; init; } = string.Empty;
    public string? AvatarUrl { get; init; }
    public string Role { get; init; } = string.Empty;
    public bool IsSuperAdmin { get; init; }
    public string Message { get; init; } = string.Empty;
}
