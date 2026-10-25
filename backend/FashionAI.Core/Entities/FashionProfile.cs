namespace FashionAI.Core.Entities;

public class FashionProfile
{
    public int Id { get; set; }
    public int UserId { get; set; }
    public int HeightCm { get; set; }
    public int WeightKg { get; set; }
    public string PreferredStyles { get; set; } = string.Empty;
    public decimal BudgetFrom { get; set; }
    public decimal BudgetTo { get; set; }
    public string PrimaryOccasion { get; set; } = string.Empty;

    public User User { get; set; } = null!;
}
