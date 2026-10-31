namespace FashionAI.Core.Entities;

public class SavedOutfit
{
    public int Id { get; set; }
    public int UserId { get; set; }
    public int? RunId { get; set; }
    public string ItemsSnapshotJson { get; set; } = "[]";
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public User User { get; set; } = null!;
    public AiRecommendationRun? Run { get; set; }
}
