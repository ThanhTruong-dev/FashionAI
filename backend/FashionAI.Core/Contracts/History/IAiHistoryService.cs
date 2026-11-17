using FashionAI.Core.Contracts.Recommendation;

namespace FashionAI.Core.Contracts.History;

public interface IAiHistoryService
{
    Task<int> SaveRecommendationRunAsync(
        int userId,
        string? imagePath,
        UserPreferences? preferences,
        ProductFilters? filters,
        string? bodyShape,
        AiRecommendationResponse aiResponse,
        CancellationToken cancellationToken = default);

    Task<string> SaveAnalysisImageAsync(
        int userId,
        Stream imageStream,
        string fileName,
        string contentType,
        CancellationToken cancellationToken = default);

    Task<AiHistoryPageResponse> GetUserHistoryAsync(
        int userId,
        int page = 1,
        int pageSize = 20,
        CancellationToken cancellationToken = default);

    Task<AiAnalysisHistoryDetailDto?> GetHistoryDetailAsync(
        int userId,
        int requestId,
        CancellationToken cancellationToken = default);

    Task<string?> GetHistoryImagePathAsync(
        int userId,
        int requestId,
        CancellationToken cancellationToken = default);
}

