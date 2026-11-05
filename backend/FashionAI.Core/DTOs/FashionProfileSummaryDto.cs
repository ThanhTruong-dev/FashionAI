namespace FashionAI.Core.DTOs;

public sealed class FashionProfileSummaryDto
{
    public decimal Height { get; init; }
    public decimal Weight { get; init; }
    public IReadOnlyList<string> FavoriteStyles { get; init; } = [];
    public decimal MinBudget { get; init; }
    public decimal MaxBudget { get; init; }
    public IReadOnlyList<string> PreferredOccasions { get; init; } = [];
    public int ProfileCompletionPercentage { get; init; }
}
