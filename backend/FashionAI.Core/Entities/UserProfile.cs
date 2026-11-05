namespace FashionAI.Core.Entities;

public class UserProfile
{
    public int Id { get; set; }
    public int UserId { get; set; }
    public string DisplayName { get; set; } = "";
    public string? AvatarUrl { get; set; }
    public string? Bio { get; set; }
    public bool IsProfilePublic { get; set; } = true;
    public bool ReceiveWeeklyStyleEmails { get; set; }

    public User User { get; set; } = null!;
}
