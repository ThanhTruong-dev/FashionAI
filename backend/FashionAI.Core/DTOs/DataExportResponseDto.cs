namespace FashionAI.Core.DTOs;

public sealed class DataExportResponseDto
{
    public Guid RequestId { get; init; }
    public string Status { get; init; } = string.Empty;
    public DateTime RequestedAt { get; init; }
    public string? DownloadUrl { get; init; }
}
