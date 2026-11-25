using FashionAI.Core.Contracts.Recommendation;

namespace FashionAI.Core.Interfaces;

public interface IRecommendationExclusionService
{
    Task<ProductFilters?> MergeDislikedExclusionsAsync(
        int userId,
        ProductFilters? filters,
        CancellationToken cancellationToken = default);

    Task<(ProductFilters? Filters, IReadOnlyList<string> ProductKeys)> MergeRecentRecommendationExclusionsAsync(
        int userId,
        UserPreferences? preferences,
        ProductFilters? filters,
        string? bodyShape,
        CancellationToken cancellationToken = default);
}
