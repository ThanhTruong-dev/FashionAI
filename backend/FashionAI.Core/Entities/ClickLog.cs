namespace FashionAI.Core.Entities;

public class ClickLog
{
    public int Id { get; set; }
    public int ProductId { get; set; }
    public int? UserId { get; set; }
    public string IpAddress { get; set; } = string.Empty;
    public DateTime ClickedAt { get; set; } = DateTime.UtcNow;

    public Product Product { get; set; } = null!;
}
