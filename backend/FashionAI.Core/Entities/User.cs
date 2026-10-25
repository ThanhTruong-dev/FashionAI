namespace FashionAI.Core.Entities;

public class User
{
    public int Id { get; set; }
    public string FullName { get; set; } = string.Empty;
    public string Username { get; set; } = string.Empty;
    public string Email { get; set; } = string.Empty;
    public string PasswordHash { get; set; } = string.Empty;
    public string Role { get; set; } = "Shopper";
    public bool IsMerchantVerified { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public FashionProfile? FashionProfile { get; set; }
    public ICollection<Product> Products { get; set; } = new List<Product>();
    public ICollection<Post> Posts { get; set; } = new List<Post>();
}
