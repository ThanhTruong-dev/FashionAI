namespace FashionAI.Core.Entities;

public class User
{
    public int Id { get; set; }
    public Guid PublicId { get; set; } = Guid.NewGuid();
    public string Username { get; set; } = string.Empty;
    public string Email { get; set; } = string.Empty;
    public string? GoogleSubject { get; set; }
    public string? FacebookSubject { get; set; }
    public string PasswordHash { get; set; } = string.Empty;
    public string Status { get; set; } = "active";
    public bool IsEmailVerified { get; set; }
    public DateTime? LastPasswordChangedAt { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}
