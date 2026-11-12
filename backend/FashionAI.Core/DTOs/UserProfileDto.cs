namespace FashionAI.Core.DTOs;

public sealed class UserProfileDto
{
    public Guid UserId { get; init; }
    public int AccountId { get; init; }
    public string? AvatarUrl { get; init; }
    public string DisplayName { get; init; } = string.Empty;
    public string Username { get; init; } = string.Empty;
    public string? Bio { get; init; }
    public string Email { get; init; } = string.Empty;
    public bool IsEmailVerified { get; init; }
    public bool IsProfilePublic { get; init; }
    public bool ReceiveWeeklyStyleEmails { get; init; }
}
