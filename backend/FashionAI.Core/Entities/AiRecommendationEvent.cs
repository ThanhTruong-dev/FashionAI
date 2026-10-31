namespace FashionAI.Core.Entities;

public class AiRecommendationEvent
{
    public int Id { get; set; }
    public int RunId { get; set; }
    public int? ItemId { get; set; }
    public int? UserId { get; set; }
    public string EventType { get; set; } = "";
    public string? SessionId { get; set; }
    public string MetadataJson { get; set; } = "{}";
    public DateTime OccurredAt { get; set; } = DateTime.UtcNow;

    public AiRecommendationRun Run { get; set; } = null!;
    public User? User { get; set; }
    public AiRecommendationItem? Item { get; set; }
}
