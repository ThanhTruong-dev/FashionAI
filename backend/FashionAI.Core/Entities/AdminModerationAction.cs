namespace FashionAI.Core.Entities;

public class AdminModerationAction
{
    public int Id { get; set; }
    public int AdminUserId { get; set; }
    public int? ReportId { get; set; }
    public int? PostId { get; set; }
    public int? TargetUserId { get; set; }
    public int? MerchantId { get; set; }
    public string Action { get; set; } = "";
    public string? Reason { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public User AdminUser { get; set; } = null!;
    public Report? Report { get; set; }
    public Post? Post { get; set; }
    public User? TargetUser { get; set; }
    public Merchant? Merchant { get; set; }
}
