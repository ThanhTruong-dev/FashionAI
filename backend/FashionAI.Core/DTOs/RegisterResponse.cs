namespace FashionAI.Core.DTOs;

public sealed class RegisterResponse
{
    public Guid UserId { get; init; }
    public string DisplayName { get; init; } = string.Empty;
    public string Username { get; init; } = string.Empty;
    public string Email { get; init; } = string.Empty;
    public string Role { get; init; } = string.Empty;
    public string? AvatarUrl { get; init; }
    public string AccountStatus { get; init; } = string.Empty;
    public string Message { get; init; } = string.Empty;
}
