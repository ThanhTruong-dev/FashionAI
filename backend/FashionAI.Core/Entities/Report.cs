namespace FashionAI.Core.Entities;

public class Report
{
    public int Id { get; set; }
    public int ReporterId { get; set; }
    public int? PostId { get; set; }
    public int? CommentId { get; set; }
    public string Reason { get; set; } = "";
    public string Status { get; set; } = "pending";

    public User Reporter { get; set; } = null!;
    public Post? Post { get; set; }
    public Comment? Comment { get; set; }
}
