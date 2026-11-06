namespace FashionAI.Core.DTOs;

public sealed class AccountSecurityDto
{
    public DateTime? LastPasswordChangedAt { get; init; }
    public Guid CurrentSessionId { get; init; }
    public string CurrentDevice { get; init; } = "Unknown";
    public string CurrentBrowser { get; init; } = "Unknown";
    public string CurrentOperatingSystem { get; init; } = "Unknown";
    public string CurrentLocation { get; init; } = "Unknown";
    public DateTime LastLoginAt { get; init; }
}
