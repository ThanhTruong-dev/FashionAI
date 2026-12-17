using System.Data.Common;
using System.Text.Json;
using FashionAI.API.Authorization;
using FashionAI.Core.Common;
using FashionAI.Core.Contracts.Recommendation;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers.User;

[ApiController]
[Authorize]
[Route("api/v1/recommendations")]
public sealed class AiRecommendationController(
    IAiRecommendationService aiService,
    IAiHistoryService historyService,
    IVipService vipService,
    IRecommendationFeedbackRanking feedbackRanking,
    IRecommendationExclusionService exclusionService,
    IWebHostEnvironment env,
    ILogger<AiRecommendationController> logger) : ControllerBase
{
    [HttpPost("/api/v1/recommendations/", Name = "GetAiRecommendations")]
    public async Task<IActionResult> GetRecommendations(
        [FromBody] RecommendationQuery query,
        CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(ApiResponse<object?>.Failure("Vui lòng đăng nhập.", "unauthorized"));

        return await ExecuteWithReservedQuotaAsync(userId, async () =>
        {
            var effectiveFilters = await exclusionService.MergeDislikedExclusionsAsync(userId, query.Filters, cancellationToken);
            var (rotationFilters, recentProductKeys) = await exclusionService.MergeRecentRecommendationExclusionsAsync(
                userId, query.Preferences, effectiveFilters, query.BodyShape, cancellationToken);

            var hasMeasurements = query.Measurements is { } measurements &&
                                  (measurements.Bust.HasValue || measurements.Waist.HasValue || measurements.Hip.HasValue);
            var useAnalyzeFlow = hasMeasurements && (string.IsNullOrWhiteSpace(query.BodyShape) || query.BodyShape == "unknown");

            Task<AiRecommendationResponse> InvokeAsync(ProductFilters? filters) =>
                useAnalyzeFlow
                    ? aiService.AnalyzeAndRecommendAsync(
                        measurements: query.Measurements,
                        preferences: query.Preferences,
                        filters: filters,
                        source: query.Source,
                        marketplace: query.Marketplace,
                        limit: query.Limit,
                        cancellationToken: cancellationToken,
                        topN: query.TopN)
                    : aiService.GetRecommendationsAsync(
                        preferences: query.Preferences,
                        filters: filters,
                        bodyShape: query.BodyShape,
                        source: query.Source,
                        marketplace: query.Marketplace,
                        limit: query.Limit,
                        cancellationToken: cancellationToken,
                        topN: query.TopN);

            var response = await InvokeAsync(rotationFilters);
            if (response.Items.Count < response.RequestedCount && recentProductKeys.Count > 0)
            {
                logger.LogInformation(
                    "Retrying recommendation without recent-product rotation for user {UserId}; only {ReturnedCount} of {RequestedCount} items matched.",
                    userId, response.Items.Count, response.RequestedCount);
                response = await InvokeAsync(effectiveFilters);
            }

            response = await ApplyFeedbackRankingSafeAsync(userId, response, cancellationToken);
            var requestId = await PersistHistoryAsync(
                userId: userId,
                imagePath: null,
                preferences: query.Preferences,
                filters: effectiveFilters,
                bodyShape: query.BodyShape,
                response: response,
                cancellationToken: cancellationToken);

            return (response, requestId);
        }, cancellationToken);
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

        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(ApiResponse<object?>.Failure("Vui lòng đăng nhập.", "unauthorized"));

        return await ExecuteWithReservedQuotaAsync(userId, async () =>
        {
            var effectiveFilters = await exclusionService.MergeDislikedExclusionsAsync(userId, parsedFiltersResult.Value, cancellationToken);
            var (rotationFilters, recentProductKeys) = await exclusionService.MergeRecentRecommendationExclusionsAsync(
                userId, parsedPreferencesResult.Value, effectiveFilters, null, cancellationToken);

            byte[]? imageBytes = null;
            if (hasImage)
            {
                await using var uploadStream = form.Image!.OpenReadStream();
                using var memoryStream = new MemoryStream();
                await uploadStream.CopyToAsync(memoryStream, cancellationToken);
                imageBytes = memoryStream.ToArray();
            }

            async Task<AiRecommendationResponse> InvokeAnalyzeAsync(ProductFilters? filters)
            {
                using var stream = imageBytes is null ? null : new MemoryStream(imageBytes);
                return await aiService.AnalyzeAndRecommendAsync(
                    imageStream: stream,
                    fileName: form.Image?.FileName,
                    contentType: form.Image?.ContentType,
                    measurements: parsedMeasurements,
                    preferences: parsedPreferencesResult.Value,
                    filters: filters,
                    source: form.Source,
                    marketplace: form.Marketplace,
                    limit: form.Limit,
                    cancellationToken: cancellationToken,
                    topN: form.TopN);
            }

            var response = await InvokeAnalyzeAsync(rotationFilters);
            if (response.Items.Count < response.RequestedCount && recentProductKeys.Count > 0)
            {
                logger.LogInformation(
                    "Retrying analyzed recommendation without recent-product rotation for user {UserId}; only {ReturnedCount} of {RequestedCount} items matched.",
                    userId, response.Items.Count, response.RequestedCount);
                response = await InvokeAnalyzeAsync(effectiveFilters);
            }

            response = await ApplyFeedbackRankingSafeAsync(userId, response, cancellationToken);
            var requestId = await PersistAnalysisHistoryAsync(
                userId,
                imageBytes,
                form.Image,
                parsedPreferencesResult.Value,
                effectiveFilters,
                response,
                cancellationToken);

            return (response, requestId);
        }, cancellationToken);
    }

    [HttpGet("try-on-2d/status", Name = "GetTryOn2DStatus")]
    public async Task<IActionResult> GetTryOn2DStatus(CancellationToken cancellationToken = default)
    {
        try
        {
            var status = await aiService.GetTryOn2DStatusAsync(cancellationToken);
            return Ok(ApiResponse<object?>.Ok(status));
        }
        catch (AiServiceException exception)
        {
            return AiFailure(exception);
        }
    }

    [HttpPost("try-on-2d", Name = "GenerateTryOn2D")]
    [Consumes("multipart/form-data", "application/x-www-form-urlencoded")]
    public async Task<IActionResult> GenerateTryOn2D(
        [FromForm] TryOn2DForm form,
        CancellationToken cancellationToken = default)
    {
        if (form.PersonImage is not { Length: > 0 })
        {
            return InvalidInput("missing_person_image", "Vui lòng tải ảnh dáng người của bạn lên để mặc thử 2D.");
        }

        if (form.GarmentImage is not { Length: > 0 } && string.IsNullOrWhiteSpace(form.GarmentImageUrl))
        {
            return InvalidInput("missing_garment_image", "Vui lòng chọn sản phẩm có ảnh hoặc tải ảnh trang phục lên để mặc thử 2D.");
        }

        try
        {
            await using var personStream = form.PersonImage.OpenReadStream();
            await using var garment = ResolveGarmentSource(form.GarmentImage, form.GarmentImageUrl);

            var response = await aiService.GenerateTryOn2DAsync(
                personStream: personStream,
                personFileName: form.PersonImage.FileName,
                personContentType: form.PersonImage.ContentType,
                garmentStream: garment.Stream,
                garmentFileName: garment.FileName,
                garmentContentType: garment.ContentType,
                garmentImageUrl: garment.RemoteUrl,
                category: form.Category,
                garmentName: form.GarmentName,
                cancellationToken: cancellationToken);

            return Ok(ApiResponse<object?>.Ok(response));
        }
        catch (AiServiceException exception)
        {
            return AiFailure(exception);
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
        if (form.GarmentImage is not { Length: > 0 } && string.IsNullOrWhiteSpace(form.GarmentImageUrl))
        {
            return InvalidInput("missing_garment_image", "Vui lòng chọn sản phẩm có ảnh hoặc tải ảnh trang phục lên để mặc thử 3D.");
        }

        try
        {
            await using var garment = ResolveGarmentSource(form.GarmentImage, form.GarmentImageUrl);

            var response = await aiService.GenerateTryOn3DAsync(
                garmentStream: garment.Stream,
                garmentFileName: garment.FileName,
                garmentContentType: garment.ContentType,
                garmentImageUrl: garment.RemoteUrl,
                category: form.Category,
                garmentName: form.GarmentName,
                bodyShape: form.BodyShape,
                cancellationToken: cancellationToken);

            return Ok(ApiResponse<object?>.Ok(response));
        }
        catch (AiServiceException exception)
        {
            return AiFailure(exception);
        }
    }

    private ResolvedGarmentSource ResolveGarmentSource(IFormFile? garmentImage, string? garmentImageUrl)
    {
        if (garmentImage is { Length: > 0 })
        {
            return new ResolvedGarmentSource(
                garmentImage.OpenReadStream(),
                garmentImage.FileName,
                garmentImage.ContentType,
                null);
        }

        if (!string.IsNullOrWhiteSpace(garmentImageUrl) &&
            TryResolveLocalUploadsFile(garmentImageUrl, out var localPath, out var localMime))
        {
            return new ResolvedGarmentSource(
                System.IO.File.OpenRead(localPath),
                Path.GetFileName(localPath),
                localMime,
                null);
        }

        return new ResolvedGarmentSource(null, null, null, garmentImageUrl);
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

    private static bool IsSuccessfulRecommendation(AiRecommendationResponse response) =>
        string.Equals(response.Status, "ok", StringComparison.OrdinalIgnoreCase) &&
        response.Items is { Count: > 0 };

    private async Task<IActionResult> ExecuteWithReservedQuotaAsync(
        int userId,
        Func<Task<(AiRecommendationResponse Response, int? RequestId)>> recommend,
        CancellationToken cancellationToken)
    {
        int? reservationId = null;
        var finalized = false;
        IActionResult result;
        try
        {
            try
            {
                reservationId = await vipService.TryReserveAiQuotaAsync(userId, cancellationToken);
            }
            catch (Exception exception) when (exception is not OperationCanceledException)
            {
                throw new QuotaUnavailableException(exception);
            }

            if (!reservationId.HasValue)
                return StatusCode(StatusCodes.Status402PaymentRequired, ApiResponse<object?>.Failure(
                    "Bạn đã sử dụng hết lượt AI miễn phí. Vui lòng nâng cấp gói VIP để tiếp tục.",
                    "Hết lượt sử dụng AI. Vui lòng nạp thêm gói VIP."));

            var (response, requestId) = await recommend();
            cancellationToken.ThrowIfCancellationRequested();
            if (IsSuccessfulRecommendation(response))
            {
                if (requestId is not int savedRequestId)
                    return QuotaUnavailable();

                try
                {
                    await vipService.FinalizeAiQuotaAsync(userId, reservationId.Value, savedRequestId, cancellationToken);
                    finalized = true;
                }
                catch (Exception exception) when (exception is not OperationCanceledException)
                {
                    throw new QuotaUnavailableException(exception);
                }
            }
            if (requestId.HasValue)
                Response.Headers["X-Analysis-Request-Id"] = requestId.Value.ToString();

            result = Ok(ApiResponse<object?>.Ok(response));
        }
        catch (QuotaUnavailableException exception)
        {
            logger.LogError(exception.InnerException, "AI quota persistence failed for user {UserId}", userId);
            result = QuotaUnavailable();
        }
        catch (AiServiceException exception)
        {
            result = AiFailure(exception);
        }
        catch (Exception exception) when (exception is DbException or TimeoutException)
        {
            logger.LogError(exception, "Database failure during recommendation for user {UserId}", userId);
            result = CatalogUnavailable();
        }
        finally
        {
            if (reservationId.HasValue && !finalized)
            {
                using var cleanup = new CancellationTokenSource(TimeSpan.FromSeconds(10));
                try
                {
                    await vipService.RefundAiQuotaAsync(userId, reservationId.Value, cleanup.Token);
                }
                catch (Exception exception)
                {
                    logger.LogError(exception, "Failed to refund AI reservation {ReservationId} for user {UserId}",
                        reservationId.Value, userId);
                    result = QuotaUnavailable();
                }
            }
        }
        return result;
    }

    private async Task<AiRecommendationResponse> ApplyFeedbackRankingSafeAsync(
        int userId,
        AiRecommendationResponse response,
        CancellationToken cancellationToken)
    {
        try
        {
            return await feedbackRanking.ApplyAsync(userId, response, cancellationToken);
        }
        catch (Exception ex) when (ex is DbException or TimeoutException)
        {
            logger.LogWarning(ex, "Skipping feedback ranking due to SQL Server error for user {UserId}: {Message}", userId, ex.Message);
            return response;
        }
    }

    private async Task<int?> PersistAnalysisHistoryAsync(
        int userId,
        byte[]? imageBytes,
        IFormFile? image,
        UserPreferences? preferences,
        ProductFilters? filters,
        AiRecommendationResponse response,
        CancellationToken cancellationToken)
    {
        try
        {
            string? imagePath = null;
            if (imageBytes is not null && image is not null)
            {
                using var imageSaveStream = new MemoryStream(imageBytes);
                imagePath = await historyService.SaveAnalysisImageAsync(
                    userId,
                    imageSaveStream,
                    image.FileName,
                    image.ContentType,
                    cancellationToken);
            }

            return await PersistHistoryAsync(userId, imagePath, preferences, filters, bodyShape: null, response, cancellationToken);
        }
        catch (Exception exception) when (exception is not OperationCanceledException)
        {
            logger.LogError(exception, "Failed to persist analysis history for user {UserId}", userId);
            return null;
        }
    }

    private async Task<int?> PersistHistoryAsync(
        int userId,
        string? imagePath,
        UserPreferences? preferences,
        ProductFilters? filters,
        string? bodyShape,
        AiRecommendationResponse response,
        CancellationToken cancellationToken)
    {
        try
        {
            return await historyService.SaveRecommendationRunAsync(
                userId,
                imagePath,
                preferences,
                filters,
                bodyShape,
                response,
                cancellationToken);
        }
        catch (Exception exception) when (exception is not OperationCanceledException)
        {
            logger.LogError(exception, "Failed to persist recommendation history for user {UserId}", userId);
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
        return new ObjectResult(ApiResponse<object?>.Failure(exception.Message, exception.ErrorCode)) { StatusCode = (int)exception.StatusCode };
    }

    private static IActionResult QuotaUnavailable() =>
        new ObjectResult(ApiResponse<object?>.Failure(
            "Không thể cập nhật lượt AI. Vui lòng thử lại sau.", "quota_unavailable"))
        { StatusCode = StatusCodes.Status503ServiceUnavailable };

    private static IActionResult InvalidInput(string title, string detail) =>
        new ObjectResult(ProblemDetailsFor(title, detail)) { StatusCode = StatusCodes.Status422UnprocessableEntity };

    private static IActionResult CatalogUnavailable() =>
        new ObjectResult(ProblemDetailsFor("catalog_unavailable", "Unable to read products catalog from database. Please try again later."))
        {
            StatusCode = StatusCodes.Status503ServiceUnavailable
        };

    private static ProblemDetails ProblemDetailsFor(string title, string detail) => new() { Title = title, Detail = detail };

    private sealed class QuotaUnavailableException(Exception innerException)
        : Exception("AI quota persistence failed.", innerException);

    private sealed record ParseResult<T>(T? Value, IActionResult? Error)
    {
        public bool IsSuccess => Error is null;
    }

    private sealed class ResolvedGarmentSource(
        Stream? stream,
        string? fileName,
        string? contentType,
        string? remoteUrl) : IAsyncDisposable
    {
        public Stream? Stream { get; } = stream;
        public string? FileName { get; } = fileName;
        public string? ContentType { get; } = contentType;
        public string? RemoteUrl { get; } = remoteUrl;

        public async ValueTask DisposeAsync()
        {
            if (Stream is not null)
            {
                await Stream.DisposeAsync();
            }
        }
    }
}

public sealed class AnalyzeRecommendationForm
{
    [FromForm(Name = "image")] public IFormFile? Image { get; init; }
    [FromForm(Name = "bust")] public double? Bust { get; init; }
    [FromForm(Name = "waist")] public double? Waist { get; init; }
    [FromForm(Name = "hip")] public double? Hip { get; init; }
    [FromForm(Name = "measurements")] public string? Measurements { get; init; }
    [FromForm(Name = "preferences")] public string? Preferences { get; init; }
    [FromForm(Name = "filters")] public string? Filters { get; init; }
    [FromForm(Name = "source")] public string Source { get; init; } = "all";
    [FromForm(Name = "marketplace")] public string? Marketplace { get; init; }
    [FromForm(Name = "limit")] public int Limit { get; init; } = 1000;
    [FromForm(Name = "top_n")] public int TopN { get; init; } = 3;
}

public sealed class TryOn2DForm
{
    [FromForm(Name = "personImage")] public IFormFile? PersonImage { get; init; }
    [FromForm(Name = "garmentImage")] public IFormFile? GarmentImage { get; init; }
    [FromForm(Name = "garmentImageUrl")] public string? GarmentImageUrl { get; init; }
    [FromForm(Name = "category")] public string Category { get; init; } = "auto";
    [FromForm(Name = "garmentName")] public string? GarmentName { get; init; }
}

public sealed class TryOn3DForm
{
    [FromForm(Name = "garmentImage")] public IFormFile? GarmentImage { get; init; }
    [FromForm(Name = "garmentImageUrl")] public string? GarmentImageUrl { get; init; }
    [FromForm(Name = "category")] public string Category { get; init; } = "auto";
    [FromForm(Name = "garmentName")] public string? GarmentName { get; init; }
    [FromForm(Name = "bodyShape")] public string BodyShape { get; init; } = "hourglass";
}
