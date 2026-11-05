namespace FashionAI.Core.Entities;

public class DataExportRequest
{
    public Guid RequestId { get; set; } = Guid.NewGuid();
    public int UserId { get; set; }
    public string Status { get; set; } = "requested";
    public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
    public string? DownloadUrl { get; set; }
}
