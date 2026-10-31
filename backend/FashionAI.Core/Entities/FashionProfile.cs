namespace FashionAI.Core.Entities;

public class FashionProfile
{
    public int Id { get; set; }
    public int UserId { get; set; }
    public string? BodyShape { get; set; }
    public decimal BudgetMin { get; set; }
    public decimal BudgetMax { get; set; }
    public string? Occasion { get; set; }

    public User User { get; set; } = null!;
}
