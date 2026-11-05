namespace FashionAI.Core.Entities;

public class AiAnalysisRequest
{
    public int Id { get; set; }
    public int UserId { get; set; }
    public string ImagePath { get; set; } = "";
    public string Status { get; set; } = "pending";
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public User User { get; set; } = null!;
}
