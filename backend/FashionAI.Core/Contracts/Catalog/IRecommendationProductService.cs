namespace FashionAI.Core.Contracts.Catalog;

public interface IRecommendationProductService
{
    Task<RecommendationProductPage> GetPageAsync(
        int page, int pageSize, string source, string? marketplace, CancellationToken cancellationToken);

    Task<IReadOnlyList<RecommendationProduct>> GetCandidateProductsAsync(
        int limit = 1000, string source = "all", string? marketplace = null, CancellationToken cancellationToken = default);
}
