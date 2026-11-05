namespace FashionAI.Core.Entities;

public class FashionProfile
{
    public int Id { get; set; }
    public int UserId { get; set; }
    public decimal Height { get; set; }
    public decimal Weight { get; set; }
    public string? BodyShape { get; set; }
    public decimal BudgetMin { get; set; }
    public decimal BudgetMax { get; set; }
    public string? Occasion { get; set; }
    public DateTime LastUpdatedAt { get; set; } = DateTime.UtcNow;

    public User User { get; set; } = null!;
    public ICollection<FashionProfileStyle> Styles { get; set; } = new List<FashionProfileStyle>();
}
