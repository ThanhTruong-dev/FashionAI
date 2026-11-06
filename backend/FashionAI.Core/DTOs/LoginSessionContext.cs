namespace FashionAI.Core.DTOs;

public sealed record LoginSessionContext(
    string DeviceName,
    string Browser,
    string OperatingSystem,
    string Location,
    string IpAddress);
