namespace FashionAI.Core.Entities;

public class Post
{
    public int Id { get; set; }
    public int UserId { get; set; }
    public string Caption { get; set; } = "";
    public string Visibility { get; set; } = "public";
    public string Status { get; set; } = "active";
    public decimal NsfwScore { get; set; }
    public decimal ToxicScore { get; set; }
    public string? AiModerationFlags { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public User User { get; set; } = null!;
}
