namespace FashionAI.Core.Entities;

public class AiFeedback
{
    public int Id { get; set; }
    public int UserId { get; set; }
    public int RunId { get; set; }
    public int? ItemId { get; set; }
    public int Rating { get; set; }
    public bool? IsLiked { get; set; }
    public string? Comment { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    public User User { get; set; } = null!;
    public AiRecommendationRun Run { get; set; } = null!;
    public AiRecommendationItem? Item { get; set; }
}
