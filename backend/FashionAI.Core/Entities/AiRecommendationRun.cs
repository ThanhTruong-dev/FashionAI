namespace FashionAI.Core.Entities;

public class AiRecommendationRun
{
    public int Id { get; set; }
    public int RequestId { get; set; }
    public string ModelVersion { get; set; } = "";
    public string PreferencesJson { get; set; } = "{}";
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public AiAnalysisRequest Request { get; set; } = null!;
}
