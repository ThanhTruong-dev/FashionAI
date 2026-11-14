using System.Data.Common;
using System.Text.Json;
using FashionAI.API.Authorization;
using FashionAI.Core.Common;
using FashionAI.Core.Contracts.Recommendation;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Data.SqlClient;

namespace FashionAI.API.Controllers.User;

[ApiController]
[Authorize]
[Route("api/v1/recommendations")]
public sealed class AiRecommendationController(
    IAiRecommendationService aiService,
    IAiHistoryService historyService,
    IVipService vipService,
    IRecommendationFeedbackRanking feedbackRanking,
    ILogger<AiRecommendationController> logger) : ControllerBase
{
    [HttpPost("/api/v1/recommendations/", Name = "GetAiRecommendations")]
    public async Task<IActionResult> GetRecommendations(
        [FromBody] RecommendationQuery query,
        CancellationToken cancellationToken)
    {
        if (AuthenticatedUserResolver.TryGetUserId(User, out var userId))
        {
            if (!await CheckQuotaSafeAsync(userId, query.Source, cancellationToken))
            {
                return StatusCode(StatusCodes.Status402PaymentRequired, ApiResponse<object?>.Failure(
                    "Bạn đã sử dụng hết lượt AI miễn phí. Vui lòng nâng cấp gói VIP để tiếp tục.",
                    "Hết lượt sử dụng AI. Vui lòng nạp thêm gói VIP."));
            }
        }

        try
        {
            AiRecommendationResponse response;
            var hasMeasurements = query.Measurements is { } measurements &&
                                  (measurements.Bust.HasValue || measurements.Waist.HasValue || measurements.Hip.HasValue);

            if (hasMeasurements && (string.IsNullOrWhiteSpace(query.BodyShape) || query.BodyShape == "unknown"))
            {
                response = await aiService.AnalyzeAndRecommendAsync(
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

            if (AuthenticatedUserResolver.TryGetUserId(User, out var rankingUserId))
            {
                response = await ApplyFeedbackRankingSafeAsync(rankingUserId, response, cancellationToken);
            }

            var requestId = await PersistHistoryAsync(
                imagePath: null,
                preferences: query.Preferences,
                filters: query.Filters,
                bodyShape: query.BodyShape,
                response,
                cancellationToken);

            if (AuthenticatedUserResolver.TryGetUserId(User, out var deductUserId) &&
                IsSuccessfulRecommendation(response))
            {
                await DeductQuotaSafeAsync(deductUserId, requestId, cancellationToken);
            }

            return Ok(ApiResponse<object?>.Ok(response));
        }
        catch (AiServiceException exception)
        {
            return AiFailure(exception);
        }
        catch (Exception exception) when (exception is SqlException or TimeoutException or DbException)
        {
            logger.LogError(exception, "Database catalog read failure during recommendation: {Message}", exception.Message);
            return CatalogUnavailable();
        }
    }

    [HttpPost("analyze", Name = "AnalyzeImageAndRecommend")]
    [Consumes("multipart/form-data")]
    public async Task<IActionResult> AnalyzeAndRecommend(
        [FromForm] AnalyzeRecommendationForm form,
        CancellationToken cancellationToken = default)
    {
        var parsedMeasurementsResult = TryParse<BodyMeasurements>(form.Measurements, "measurements");
        if (!parsedMeasurementsResult.IsSuccess) return parsedMeasurementsResult.Error!;

        var parsedMeasurements = form.Bust.HasValue || form.Waist.HasValue || form.Hip.HasValue
            ? new BodyMeasurements(form.Bust, form.Waist, form.Hip)
            : parsedMeasurementsResult.Value;
        var hasImage = form.Image is { Length: > 0 };
        var hasValidMeasurements = parsedMeasurements is { } bodyMeasurements &&
                                   (bodyMeasurements.Bust.HasValue || bodyMeasurements.Waist.HasValue || bodyMeasurements.Hip.HasValue);
        if (!hasImage && !hasValidMeasurements)
        {
            return InvalidInput("missing_input", "Vui lòng tải ảnh toàn thân hoặc nhập số đo 3 vòng (ngực, eo, hông).");
        }

        var parsedPreferencesResult = TryParse<UserPreferences>(form.Preferences, "preferences");
        if (!parsedPreferencesResult.IsSuccess) return parsedPreferencesResult.Error!;
        var parsedFiltersResult = TryParse<ProductFilters>(form.Filters, "filters");
        if (!parsedFiltersResult.IsSuccess) return parsedFiltersResult.Error!;

        if (AuthenticatedUserResolver.TryGetUserId(User, out var userId))
        {
            if (!await CheckQuotaSafeAsync(userId, form.Source, cancellationToken))
            {
                return StatusCode(StatusCodes.Status402PaymentRequired, ApiResponse<object?>.Failure(
                    "Bạn đã sử dụng hết lượt AI miễn phí. Vui lòng nâng cấp gói VIP để tiếp tục.",
                    "Hết lượt sử dụng AI. Vui lòng nạp thêm gói VIP."));
            }
        }

        try
        {
            byte[]? imageBytes = null;
            if (hasImage)
            {
                await using var uploadStream = form.Image!.OpenReadStream();
                using var memoryStream = new MemoryStream();
                await uploadStream.CopyToAsync(memoryStream, cancellationToken);
                imageBytes = memoryStream.ToArray();
            }

            using var aiImageStream = imageBytes is null ? null : new MemoryStream(imageBytes);
            var response = await aiService.AnalyzeAndRecommendAsync(
                imageStream: aiImageStream,
                fileName: form.Image?.FileName,
                contentType: form.Image?.ContentType,
                measurements: parsedMeasurements,
                preferences: parsedPreferencesResult.Value,
                filters: parsedFiltersResult.Value,
                source: form.Source,
                marketplace: form.Marketplace,
                limit: form.Limit,
                cancellationToken: cancellationToken);

            if (AuthenticatedUserResolver.TryGetUserId(User, out var rankingUserId))
            {
                response = await ApplyFeedbackRankingSafeAsync(rankingUserId, response, cancellationToken);
            }

            var requestId = await PersistAnalysisHistoryAsync(
                imageBytes,
                form.Image,
                parsedPreferencesResult.Value,
                parsedFiltersResult.Value,
                response,
                cancellationToken);

            if (AuthenticatedUserResolver.TryGetUserId(User, out var deductUserId) &&
                IsSuccessfulRecommendation(response))
            {
                await DeductQuotaSafeAsync(deductUserId, requestId, cancellationToken);
            }

            return Ok(ApiResponse<object?>.Ok(response));
        }
        catch (AiServiceException exception)
        {
            return AiFailure(exception);
        }
        catch (Exception exception) when (exception is SqlException or TimeoutException or DbException)
        {
            logger.LogError(exception, "Database catalog read failure during image recommendation: {Message}", exception.Message);
            return CatalogUnavailable();
        }
    }

    private static bool IsSuccessfulRecommendation(AiRecommendationResponse response) =>
        string.Equals(response.Status, "ok", StringComparison.OrdinalIgnoreCase) &&
        response.Items is { Count: > 0 };

    private async Task<bool> CheckQuotaSafeAsync(int userId, string? source, CancellationToken cancellationToken)
    {
        try
        {
            return await vipService.HasAvailableQuotaAsync(userId, cancellationToken);
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException or DbException)
        {
            if (string.Equals(source?.Trim(), "sql_server", StringComparison.OrdinalIgnoreCase))
            {
                throw;
            }
            logger.LogError(ex, "SQL Server unavailable during quota check for user {UserId}: {Message}. Allowing H&M fallback.", userId, ex.Message);
            return true;
        }
    }

    private async Task<AiRecommendationResponse> ApplyFeedbackRankingSafeAsync(
        int userId, AiRecommendationResponse response, CancellationToken cancellationToken)
    {
        try
        {
            return await feedbackRanking.ApplyAsync(userId, response, cancellationToken);
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException or DbException)
        {
            logger.LogWarning(ex, "Skipping feedback ranking due to SQL Server error for user {UserId}: {Message}", userId, ex.Message);
            return response;
        }
    }

    private async Task DeductQuotaSafeAsync(int userId, int? requestId, CancellationToken cancellationToken)
    {
        try
        {
            await vipService.DeductAiQuotaAsync(userId, requestId, cancellationToken);
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException or DbException)
        {
            logger.LogError(ex, "Failed to deduct AI quota for user {UserId} due to SQL Server error: {Message}", userId, ex.Message);
        }
    }

    private async Task<int?> PersistAnalysisHistoryAsync(
        byte[]? imageBytes,
        IFormFile? image,
        UserPreferences? preferences,
        ProductFilters? filters,
        AiRecommendationResponse response,
        CancellationToken cancellationToken)
    {
        var userId = AuthenticatedUserResolver.GetUserId(HttpContext);
        if (!userId.HasValue) return null;

        try
        {
            string? imagePath = null;
            if (imageBytes is not null && image is not null)
            {
                using var imageSaveStream = new MemoryStream(imageBytes);
                imagePath = await historyService.SaveAnalysisImageAsync(
                    userId.Value,
                    imageSaveStream,
                    image.FileName,
                    image.ContentType,
                    cancellationToken);
            }

            var requestId = await historyService.SaveRecommendationRunAsync(
                userId.Value,
                imagePath,
                preferences,
                filters,
                bodyShape: null,
                response,
                cancellationToken);
            Response.Headers["X-Analysis-Request-Id"] = requestId.ToString();
            return requestId;
        }
        catch (Exception exception)
        {
            logger.LogError(exception, "Failed to persist analysis history for user {UserId}", userId.Value);
            return null;
        }
    }

    private async Task<int?> PersistHistoryAsync(
        string? imagePath,
        UserPreferences? preferences,
        ProductFilters? filters,
        string? bodyShape,
        AiRecommendationResponse response,
        CancellationToken cancellationToken)
    {
        var userId = AuthenticatedUserResolver.GetUserId(HttpContext);
        if (!userId.HasValue) return null;

        try
        {
            var requestId = await historyService.SaveRecommendationRunAsync(
                userId.Value,
                imagePath,
                preferences,
                filters,
                bodyShape,
                response,
                cancellationToken);
            Response.Headers["X-Analysis-Request-Id"] = requestId.ToString();
            return requestId;
        }
        catch (Exception exception)
        {
            logger.LogError(exception, "Failed to persist recommendation history for user {UserId}", userId.Value);
            return null;
        }
    }

    private static ParseResult<T> TryParse<T>(string? json, string fieldName)
    {
        if (string.IsNullOrWhiteSpace(json)) return new(default, null);
        try
        {
            return new(JsonSerializer.Deserialize<T>(json), null);
        }
        catch (JsonException)
        {
            return new(default, new ObjectResult(ProblemDetailsFor("invalid_json", $"{fieldName} field must contain valid JSON."))
            {
                StatusCode = StatusCodes.Status422UnprocessableEntity
            });
        }
    }

    private IActionResult AiFailure(AiServiceException exception)
    {
        logger.LogWarning(exception, "AI service error {StatusCode} [{ErrorCode}]: {Message}", (int)exception.StatusCode, exception.ErrorCode, exception.Message);
        return new ObjectResult(ProblemDetailsFor(exception.ErrorCode, exception.Message)) { StatusCode = (int)exception.StatusCode };
    }

    private static IActionResult InvalidInput(string title, string detail) =>
        new ObjectResult(ProblemDetailsFor(title, detail)) { StatusCode = StatusCodes.Status422UnprocessableEntity };

    private static IActionResult CatalogUnavailable() =>
        new ObjectResult(ProblemDetailsFor("catalog_unavailable", "Unable to read products catalog from database. Please try again later."))
        {
            StatusCode = StatusCodes.Status503ServiceUnavailable
        };

    private static ProblemDetails ProblemDetailsFor(string title, string detail) => new() { Title = title, Detail = detail };

    private sealed record ParseResult<T>(T? Value, IActionResult? Error)
    {
        public bool IsSuccess => Error is null;
    }
}

public sealed class AnalyzeRecommendationForm
{
    [FromForm(Name = "image")]
    public IFormFile? Image { get; init; }

    [FromForm(Name = "bust")]
    public double? Bust { get; init; }

    [FromForm(Name = "waist")]
    public double? Waist { get; init; }

    [FromForm(Name = "hip")]
    public double? Hip { get; init; }

    [FromForm(Name = "measurements")]
    public string? Measurements { get; init; }

    [FromForm(Name = "preferences")]
    public string? Preferences { get; init; }

    [FromForm(Name = "filters")]
    public string? Filters { get; init; }

    [FromForm(Name = "source")]
    public string Source { get; init; } = "all";

    [FromForm(Name = "marketplace")]
    public string? Marketplace { get; init; }

    [FromForm(Name = "limit")]
    public int Limit { get; init; } = 1000;
}
