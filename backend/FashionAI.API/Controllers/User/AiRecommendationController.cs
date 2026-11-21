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
    IWebHostEnvironment env,
    ILogger<AiRecommendationController> logger) : ControllerBase
{
    [HttpPost("/api/v1/recommendations/", Name = "GetAiRecommendations")]
    public async Task<IActionResult> GetRecommendations(
        [FromBody] RecommendationQuery query,
        CancellationToken cancellationToken)
    {
        if (AuthenticatedUserResolver.TryGetUserId(User, out var userId))
        {
            if (!await vipService.HasAvailableQuotaAsync(userId, cancellationToken))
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
                response = await feedbackRanking.ApplyAsync(rankingUserId, response, cancellationToken);
            await PersistHistoryAsync(
                imagePath: null,
                preferences: query.Preferences,
                filters: query.Filters,
                bodyShape: query.BodyShape,
                response,
                cancellationToken);

            if (AuthenticatedUserResolver.TryGetUserId(User, out var deductUserId))
            {
                await vipService.DeductAiQuotaAsync(deductUserId, null, cancellationToken);
            }

            return Ok(ApiResponse<object?>.Ok(response));
        }
        catch (AiServiceException exception)
        {
            return AiFailure(exception);
        }
        catch (Exception exception) when (exception is SqlException or TimeoutException)
        {
            logger.LogError(exception, "Database catalog read failure during recommendation.");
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
            if (!await vipService.HasAvailableQuotaAsync(userId, cancellationToken))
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
                response = await feedbackRanking.ApplyAsync(rankingUserId, response, cancellationToken);
            await PersistAnalysisHistoryAsync(
                imageBytes,
                form.Image,
                parsedPreferencesResult.Value,
                parsedFiltersResult.Value,
                response,
                cancellationToken);

            if (AuthenticatedUserResolver.TryGetUserId(User, out var deductUserId))
            {
                await vipService.DeductAiQuotaAsync(deductUserId, null, cancellationToken);
            }

            return Ok(ApiResponse<object?>.Ok(response));
        }
        catch (AiServiceException exception)
        {
            return AiFailure(exception);
        }
        catch (Exception exception) when (exception is SqlException or TimeoutException)
        {
            logger.LogError(exception, "Database catalog read failure during image recommendation.");
            return CatalogUnavailable();
        }
    }

    [HttpGet("try-on-3d/status", Name = "GetTryOn3DStatus")]
    public async Task<IActionResult> GetTryOn3DStatus(CancellationToken cancellationToken = default)
    {
        try
        {
            var status = await aiService.GetTryOn3DStatusAsync(cancellationToken);
            return Ok(ApiResponse<object?>.Ok(status));
        }
        catch (AiServiceException exception)
        {
            return AiFailure(exception);
        }
    }

    [HttpPost("try-on-3d", Name = "GenerateTryOn3D")]
    [Consumes("multipart/form-data", "application/x-www-form-urlencoded")]
    public async Task<IActionResult> GenerateTryOn3D(
        [FromForm] TryOn3DForm form,
        CancellationToken cancellationToken = default)
    {
        var hasGarmentFile = form.GarmentImage is { Length: > 0 };
        var hasGarmentUrl = !string.IsNullOrWhiteSpace(form.GarmentImageUrl);
        if (!hasGarmentFile && !hasGarmentUrl)
        {
            return InvalidInput("missing_garment_image", "Vui lòng chọn sản phẩm có ảnh hoặc tải ảnh trang phục lên để mặc thử 3D.");
        }

        Stream? localGarmentStream = null;
        try
        {
            Stream? garmentStream = null;
            string? garmentFileName = null;
            string? garmentContentType = null;
            string? remoteGarmentUrl = null;

            if (hasGarmentFile)
            {
                garmentStream = form.GarmentImage!.OpenReadStream();
                garmentFileName = form.GarmentImage.FileName;
                garmentContentType = form.GarmentImage.ContentType;
            }
            else if (TryResolveLocalUploadsFile(form.GarmentImageUrl!, out var localPath, out var localMime))
            {
                localGarmentStream = System.IO.File.OpenRead(localPath);
                garmentStream = localGarmentStream;
                garmentFileName = Path.GetFileName(localPath);
                garmentContentType = localMime;
            }
            else
            {
                remoteGarmentUrl = form.GarmentImageUrl;
            }

            try
            {
                var response = await aiService.GenerateTryOn3DAsync(
                    garmentStream: garmentStream,
                    garmentFileName: garmentFileName,
                    garmentContentType: garmentContentType,
                    garmentImageUrl: remoteGarmentUrl,
                    category: form.Category,
                    garmentName: form.GarmentName,
                    bodyShape: form.BodyShape,
                    cancellationToken: cancellationToken);

                return Ok(ApiResponse<object?>.Ok(response));
            }
            finally
            {
                if (hasGarmentFile && garmentStream is not null)
                {
                    await garmentStream.DisposeAsync();
                }
            }
        }
        catch (AiServiceException exception)
        {
            return AiFailure(exception);
        }
        finally
        {
            if (localGarmentStream is not null)
            {
                await localGarmentStream.DisposeAsync();
            }
        }
    }

    private bool TryResolveLocalUploadsFile(string rawUrl, out string fullPath, out string contentType)
    {
        fullPath = string.Empty;
        contentType = "image/jpeg";

        var pathPart = rawUrl.Trim();
        if (Uri.TryCreate(pathPart, UriKind.Absolute, out var uri))
        {
            var reqHost = Request.Host.Host;
            if (!string.Equals(uri.Host, reqHost, StringComparison.OrdinalIgnoreCase) &&
                !string.Equals(uri.Host, "localhost", StringComparison.OrdinalIgnoreCase) &&
                !string.Equals(uri.Host, "127.0.0.1", StringComparison.OrdinalIgnoreCase))
            {
                return false;
            }
            pathPart = uri.AbsolutePath;
        }

        if (!pathPart.StartsWith("/uploads/", StringComparison.OrdinalIgnoreCase))
        {
            return false;
        }

        var pathSegments = pathPart["/uploads/".Length..].Split('/');
        if (pathSegments.Length < 2 ||
            !new[] { "posts", "avatars", "products", "campaigns" }.Contains(pathSegments[0], StringComparer.OrdinalIgnoreCase) ||
            pathSegments.Any(segment => string.IsNullOrWhiteSpace(segment) || segment is "." or ".." ||
                segment.IndexOfAny(['\\', ':', '%', '?', '#']) >= 0) ||
            Path.GetExtension(pathSegments[^1]).ToLowerInvariant() is not (".jpg" or ".jpeg" or ".png" or ".webp"))
        {
            return false;
        }

        // Only public upload directories can be used as catalog garment sources.
        var uploadsRoot = Path.GetFullPath(Path.Combine(env.ContentRootPath, "uploads"));
        var relativeSubPath = pathPart["/uploads/".Length..].Replace('/', Path.DirectorySeparatorChar);
        var candidate = Path.GetFullPath(Path.Combine(uploadsRoot, relativeSubPath));

        if (!candidate.StartsWith(uploadsRoot + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase) ||
            !System.IO.File.Exists(candidate))
        {
            return false;
        }

        contentType = Path.GetExtension(candidate).ToLowerInvariant() switch
        {
            ".png" => "image/png",
            ".webp" => "image/webp",
            _ => "image/jpeg"
        };
        fullPath = candidate;
        return true;
    }

    private async Task PersistAnalysisHistoryAsync(
        byte[]? imageBytes,
        IFormFile? image,
        UserPreferences? preferences,
        ProductFilters? filters,
        AiRecommendationResponse response,
        CancellationToken cancellationToken)
    {
        var userId = AuthenticatedUserResolver.GetUserId(HttpContext);
        if (!userId.HasValue) return;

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
        }
        catch (Exception exception)
        {
            logger.LogError(exception, "Failed to persist analysis history for user {UserId}", userId.Value);
        }
    }

    private async Task PersistHistoryAsync(
        string? imagePath,
        UserPreferences? preferences,
        ProductFilters? filters,
        string? bodyShape,
        AiRecommendationResponse response,
        CancellationToken cancellationToken)
    {
        var userId = AuthenticatedUserResolver.GetUserId(HttpContext);
        if (!userId.HasValue) return;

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
        }
        catch (Exception exception)
        {
            logger.LogError(exception, "Failed to persist recommendation history for user {UserId}", userId.Value);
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
        return new ObjectResult(ApiResponse<object?>.Failure(exception.Message, exception.ErrorCode)) { StatusCode = (int)exception.StatusCode };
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

public sealed class TryOn3DForm
{
    [FromForm(Name = "garmentImage")]
    public IFormFile? GarmentImage { get; init; }

    [FromForm(Name = "garmentImageUrl")]
    public string? GarmentImageUrl { get; init; }

    [FromForm(Name = "category")]
    public string Category { get; init; } = "auto";

    [FromForm(Name = "garmentName")]
    public string? GarmentName { get; init; }

    [FromForm(Name = "bodyShape")]
    public string BodyShape { get; init; } = "hourglass";
}
