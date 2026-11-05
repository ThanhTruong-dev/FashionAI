using System.Text.Json;
using FashionAI.Core.Common;
using FashionAI.API.History;
using Microsoft.AspNetCore.Http.HttpResults;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Data.SqlClient;
using FashionAI.API.Common;

namespace FashionAI.API.Recommendation;

public static class AiRecommendationEndpoints
{
    public static IEndpointRouteBuilder MapAiRecommendations(this IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup("/api/v1/recommendations");
        group.AddEndpointFilter<ApiResponseEndpointFilter>();

        group.MapPost("/", GetRecommendationsWithoutImageAsync)
            .WithName("GetAiRecommendations")
            .WithSummary("Get Top 10 recommendations based on preferences, filters, and SQL Server catalog (without image).")
            .WithDescription("Pushes live candidate catalog from SQL Server to FastAPI /v1/recommendations. Automatically persists history when authenticated.");

        group.MapPost("/analyze", AnalyzeAndRecommendAsync)
            .WithName("AnalyzeImageAndRecommend")
            .WithSummary("Analyze uploaded body photo and get personalized Top 10 product recommendations.")
            .WithDescription("Accepts multipart/form-data with user photo (JPEG/PNG/WEBP <= 10 MiB) and preferences, pushing SQL Server candidates to FastAPI /v1/analyze-and-recommend. Automatically persists history and safe image path when authenticated.")
            .DisableAntiforgery();

        return endpoints;
    }

    private static async Task<IResult> GetRecommendationsWithoutImageAsync(
        [FromBody] RecommendationQuery query,
        HttpContext httpContext,
        IAiRecommendationService aiService,
        IAiHistoryService historyService,
        ILogger<AiRecommendationService> logger,
        CancellationToken cancellationToken)
    {
        try
        {
            AiRecommendationResponse response;
            var hasMeasurements = query.Measurements != null && (query.Measurements.Bust.HasValue || query.Measurements.Waist.HasValue || query.Measurements.Hip.HasValue);
            if (hasMeasurements && (string.IsNullOrWhiteSpace(query.BodyShape) || query.BodyShape == "unknown"))
            {
                response = await aiService.AnalyzeAndRecommendAsync(
                    imageStream: null,
                    fileName: null,
                    contentType: null,
                    measurements: query.Measurements,
                    preferences: query.Preferences,
                    filters: query.Filters,
                    source: query.Source,
                    marketplace: query.Marketplace,
                    limit: query.Limit,
                    cancellationToken: cancellationToken);
            }
            else
            {
                response = await aiService.GetRecommendationsAsync(
                    preferences: query.Preferences,
                    filters: query.Filters,
                    bodyShape: query.BodyShape,
                    source: query.Source,
                    marketplace: query.Marketplace,
                    limit: query.Limit,
                    cancellationToken: cancellationToken);
            }

            var userId = AiHistoryEndpoints.GetAuthenticatedUserId(httpContext);
            if (userId.HasValue)
            {
                try
                {
                    var requestId = await historyService.SaveRecommendationRunAsync(
                        userId: userId.Value,
                        imagePath: null,
                        preferences: query.Preferences,
                        filters: query.Filters,
                        bodyShape: query.BodyShape,
                        aiResponse: response,
                        cancellationToken: cancellationToken);

                    httpContext.Response.Headers["X-Analysis-Request-Id"] = requestId.ToString();
                }
                catch (Exception ex)
                {
                    logger.LogError(ex, "Failed to persist recommendation history for user {UserId}", userId.Value);
                }
            }

            return TypedResults.Ok(response);
        }
        catch (AiServiceException ex)
        {
            logger.LogWarning(ex, "AI service error {StatusCode} [{ErrorCode}]: {Message}", (int)ex.StatusCode, ex.ErrorCode, ex.Message);
            return TypedResults.Problem(
                statusCode: (int)ex.StatusCode,
                title: ex.ErrorCode,
                detail: ex.Message);
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        {
            logger.LogError(ex, "Database catalog read failure during recommendation.");
            return TypedResults.Problem(
                statusCode: StatusCodes.Status503ServiceUnavailable,
                title: "catalog_unavailable",
                detail: "Unable to read products catalog from database. Please try again later.");
        }
    }

    private static async Task<IResult> AnalyzeAndRecommendAsync(
        IFormFile? image,
        [FromForm] double? bust = null,
        [FromForm] double? waist = null,
        [FromForm] double? hip = null,
        [FromForm] string? measurements = null,
        [FromForm] string? preferences = null,
        [FromForm] string? filters = null,
        [FromForm] string source = "all",
        [FromForm] string? marketplace = null,
        [FromForm] int limit = 1000,
        HttpContext httpContext = null!,
        IAiRecommendationService aiService = null!,
        IAiHistoryService historyService = null!,
        ILogger<AiRecommendationService> logger = null!,
        CancellationToken cancellationToken = default!)
    {
        BodyMeasurements? parsedMeasurements = null;
        if (bust.HasValue || waist.HasValue || hip.HasValue)
        {
            parsedMeasurements = new BodyMeasurements(bust, waist, hip);
        }
        else if (!string.IsNullOrWhiteSpace(measurements))
        {
            try
            {
                parsedMeasurements = JsonSerializer.Deserialize<BodyMeasurements>(measurements);
            }
            catch (JsonException)
            {
                return TypedResults.Problem(
                    statusCode: StatusCodes.Status422UnprocessableEntity,
                    title: "invalid_json",
                    detail: "measurements field must contain valid JSON.");
            }
        }

        var hasImage = image != null && image.Length > 0;
        var hasValidMeasurements = parsedMeasurements != null && (parsedMeasurements.Bust.HasValue || parsedMeasurements.Waist.HasValue || parsedMeasurements.Hip.HasValue);

        if (!hasImage && !hasValidMeasurements)
        {
            return TypedResults.Problem(
                statusCode: StatusCodes.Status422UnprocessableEntity,
                title: "missing_input",
                detail: "Vui lòng tải ảnh toàn thân hoặc nhập số đo 3 vòng (ngực, eo, hông).");
        }

        UserPreferences? parsedPreferences = null;
        if (!string.IsNullOrWhiteSpace(preferences))
        {
            try
            {
                parsedPreferences = JsonSerializer.Deserialize<UserPreferences>(preferences);
            }
            catch (JsonException)
            {
                return TypedResults.Problem(
                    statusCode: StatusCodes.Status422UnprocessableEntity,
                    title: "invalid_json",
                    detail: "preferences field must contain valid JSON.");
            }
        }

        ProductFilters? parsedFilters = null;
        if (!string.IsNullOrWhiteSpace(filters))
        {
            try
            {
                parsedFilters = JsonSerializer.Deserialize<ProductFilters>(filters);
            }
            catch (JsonException)
            {
                return TypedResults.Problem(
                    statusCode: StatusCodes.Status422UnprocessableEntity,
                    title: "invalid_json",
                    detail: "filters field must contain valid JSON.");
            }
        }

        try
        {
            byte[]? imageBytes = null;
            if (hasImage)
            {
                await using (var uploadStream = image!.OpenReadStream())
                {
                    using var ms = new MemoryStream();
                    await uploadStream.CopyToAsync(ms, cancellationToken);
                    imageBytes = ms.ToArray();
                }
            }

            using var aiSendStream = imageBytes != null ? new MemoryStream(imageBytes) : null;
            var response = await aiService.AnalyzeAndRecommendAsync(
                imageStream: aiSendStream,
                fileName: image?.FileName,
                contentType: image?.ContentType,
                measurements: parsedMeasurements,
                preferences: parsedPreferences,
                filters: parsedFilters,
                source: source,
                marketplace: marketplace,
                limit: limit,
                cancellationToken: cancellationToken);

            var userId = AiHistoryEndpoints.GetAuthenticatedUserId(httpContext);
            if (userId.HasValue)
            {
                try
                {
                    string? savedImagePath = null;
                    if (imageBytes != null && image != null)
                    {
                        using var imageSaveStream = new MemoryStream(imageBytes);
                        savedImagePath = await historyService.SaveAnalysisImageAsync(
                            userId.Value,
                            imageSaveStream,
                            image.FileName,
                            image.ContentType,
                            cancellationToken);
                    }

                    var requestId = await historyService.SaveRecommendationRunAsync(
                        userId: userId.Value,
                        imagePath: savedImagePath,
                        preferences: parsedPreferences,
                        filters: parsedFilters,
                        bodyShape: null,
                        aiResponse: response,
                        cancellationToken: cancellationToken);

                    httpContext.Response.Headers["X-Analysis-Request-Id"] = requestId.ToString();
                }
                catch (Exception ex)
                {
                    logger.LogError(ex, "Failed to persist analysis history for user {UserId}", userId.Value);
                }
            }

            return TypedResults.Ok(response);
        }
        catch (AiServiceException ex)
        {
            logger.LogWarning(ex, "AI service error {StatusCode} [{ErrorCode}]: {Message}", (int)ex.StatusCode, ex.ErrorCode, ex.Message);
            return TypedResults.Problem(
                statusCode: (int)ex.StatusCode,
                title: ex.ErrorCode,
                detail: ex.Message);
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        {
            logger.LogError(ex, "Database catalog read failure during image recommendation.");
            return TypedResults.Problem(
                statusCode: StatusCodes.Status503ServiceUnavailable,
                title: "catalog_unavailable",
                detail: "Unable to read products catalog from database. Please try again later.");
        }
    }
}
