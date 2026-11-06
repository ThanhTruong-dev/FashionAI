namespace FashionAI.Core.DTOs;

public sealed class LoginSessionDto
{
    public Guid SessionId { get; init; }
    public string DeviceName { get; init; } = "Unknown";
    public string Browser { get; init; } = "Unknown";
    public string OperatingSystem { get; init; } = "Unknown";
    public string Location { get; init; } = "Unknown";
    public string IpAddress { get; init; } = "Unknown";
    public DateTime LastActiveAt { get; init; }
    public bool IsCurrentSession { get; init; }
}
