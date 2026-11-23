namespace FashionAI.Core.Contracts.Recommendation;

public interface IAiRecommendationService
{
    Task<AiRecommendationResponse> GetRecommendationsAsync(
        UserPreferences? preferences = null,
        ProductFilters? filters = null,
        string? bodyShape = "unknown",
        string source = "all",
        string? marketplace = null,
        int limit = 1000,
        CancellationToken cancellationToken = default,
        int topN = 3);

    Task<AiRecommendationResponse> AnalyzeAndRecommendAsync(
        Stream? imageStream = null,
        string? fileName = null,
        string? contentType = null,
        BodyMeasurements? measurements = null,
        UserPreferences? preferences = null,
        ProductFilters? filters = null,
        string source = "all",
        string? marketplace = null,
        int limit = 1000,
        CancellationToken cancellationToken = default,
        int topN = 3);

    Task<object?> GetTryOn3DStatusAsync(
        CancellationToken cancellationToken = default);

    Task<object?> GenerateTryOn3DAsync(
        Stream? garmentStream = null,
        string? garmentFileName = null,
        string? garmentContentType = null,
        string? garmentImageUrl = null,
        string category = "auto",
        string? garmentName = null,
        string bodyShape = "hourglass",
        CancellationToken cancellationToken = default);

    Task<object?> GetTryOn2DStatusAsync(
        CancellationToken cancellationToken = default);

    Task<object?> GenerateTryOn2DAsync(
        Stream personStream,
        string? personFileName = null,
        string? personContentType = null,
        Stream? garmentStream = null,
        string? garmentFileName = null,
        string? garmentContentType = null,
        string? garmentImageUrl = null,
        string category = "auto",
        string? garmentName = null,
        CancellationToken cancellationToken = default);
}

