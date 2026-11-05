namespace FashionAI.Core.Entities;

public class AccountDeletionRequest
{
    public Guid RequestId { get; set; } = Guid.NewGuid();
    public int UserId { get; set; }
    public string Status { get; set; } = "requested";
    public DateTime RequestedAt { get; set; } = DateTime.UtcNow;
    public DateTime? ScheduledDeletionAt { get; set; }
}
