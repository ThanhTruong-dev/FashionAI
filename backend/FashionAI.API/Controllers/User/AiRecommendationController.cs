using System.Data.Common;
using System.Text.Json;
using FashionAI.API.Authorization;
using FashionAI.Core.Common;
using FashionAI.Core.Contracts.Recommendation;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;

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
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(ApiResponse<object?>.Failure("Vui lòng đăng nhập.", "unauthorized"));

        return await ExecuteWithReservedQuotaAsync(userId, async () =>
        {
            var effectiveFilters = await MergeDislikedExclusionsSafeAsync(userId, query.Filters, cancellationToken);
            var (rotationFilters, recentProductKeys) = await MergeRecentRecommendationExclusionsSafeAsync(
                userId, query.Preferences, effectiveFilters, query.BodyShape, cancellationToken);
            AiRecommendationResponse response;
            var hasMeasurements = query.Measurements is { } measurements &&
                                  (measurements.Bust.HasValue || measurements.Waist.HasValue || measurements.Hip.HasValue);

            if (hasMeasurements && (string.IsNullOrWhiteSpace(query.BodyShape) || query.BodyShape == "unknown"))
            {
                response = await aiService.AnalyzeAndRecommendAsync(
                    measurements: query.Measurements,
                    preferences: query.Preferences,
                    filters: rotationFilters,
                    source: query.Source,
                    marketplace: query.Marketplace,
                    limit: query.Limit,
                    cancellationToken: cancellationToken,
                    topN: query.TopN);
            }
            else
            {
                response = await aiService.GetRecommendationsAsync(
                    preferences: query.Preferences,
                    filters: rotationFilters,
                    bodyShape: query.BodyShape,
                    source: query.Source,
                    marketplace: query.Marketplace,
                    limit: query.Limit,
                    cancellationToken: cancellationToken,
                    topN: query.TopN);
            }

            if (response.Items.Count < response.RequestedCount && recentProductKeys.Count > 0)
            {
                logger.LogInformation("Retrying recommendation without recent-product rotation for user {UserId}; only {ReturnedCount} of {RequestedCount} items matched.",
                    userId, response.Items.Count, response.RequestedCount);
                response = hasMeasurements && (string.IsNullOrWhiteSpace(query.BodyShape) || query.BodyShape == "unknown")
                    ? await aiService.AnalyzeAndRecommendAsync(
                        measurements: query.Measurements,
                        preferences: query.Preferences,
                        filters: effectiveFilters,
                        source: query.Source,
                        marketplace: query.Marketplace,
                        limit: query.Limit,
                        cancellationToken: cancellationToken,
                        topN: query.TopN)
                    : await aiService.GetRecommendationsAsync(
                        preferences: query.Preferences,
                        filters: effectiveFilters,
                        bodyShape: query.BodyShape,
                        source: query.Source,
                        marketplace: query.Marketplace,
                        limit: query.Limit,
                        cancellationToken: cancellationToken,
                        topN: query.TopN);
            }

            if (AuthenticatedUserResolver.TryGetUserId(User, out var rankingUserId))
            {
                response = await ApplyFeedbackRankingSafeAsync(rankingUserId, response, cancellationToken);
            }

            var requestId = await PersistHistoryAsync(
                imagePath: null,
                preferences: query.Preferences,
                filters: effectiveFilters,
                bodyShape: query.BodyShape,
                response,
                cancellationToken);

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
            var effectiveFilters = await MergeDislikedExclusionsSafeAsync(userId, parsedFiltersResult.Value, cancellationToken);
            var (rotationFilters, recentProductKeys) = await MergeRecentRecommendationExclusionsSafeAsync(
                userId, parsedPreferencesResult.Value, effectiveFilters, null, cancellationToken);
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
                filters: rotationFilters,
                source: form.Source,
                marketplace: form.Marketplace,
                limit: form.Limit,
                cancellationToken: cancellationToken,
                topN: form.TopN);

            if (response.Items.Count < response.RequestedCount && recentProductKeys.Count > 0)
            {
                logger.LogInformation("Retrying analyzed recommendation without recent-product rotation for user {UserId}; only {ReturnedCount} of {RequestedCount} items matched.",
                    userId, response.Items.Count, response.RequestedCount);
                using var retryImageStream = imageBytes is null ? null : new MemoryStream(imageBytes);
                response = await aiService.AnalyzeAndRecommendAsync(
                    imageStream: retryImageStream,
                    fileName: form.Image?.FileName,
                    contentType: form.Image?.ContentType,
                    measurements: parsedMeasurements,
                    preferences: parsedPreferencesResult.Value,
                    filters: effectiveFilters,
                    source: form.Source,
                    marketplace: form.Marketplace,
                    limit: form.Limit,
                    cancellationToken: cancellationToken,
                    topN: form.TopN);
            }

            if (AuthenticatedUserResolver.TryGetUserId(User, out var rankingUserId))
            {
                response = await ApplyFeedbackRankingSafeAsync(rankingUserId, response, cancellationToken);
            }

            var requestId = await PersistAnalysisHistoryAsync(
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
            return InvalidInput("missing_person_image", "Vui lòng tải ảnh người dùng lên để mặc thử 2D.");
        }

        var hasGarmentFile = form.GarmentImage is { Length: > 0 };
        var hasGarmentUrl = !string.IsNullOrWhiteSpace(form.GarmentImageUrl);
        if (!hasGarmentFile && !hasGarmentUrl)
        {
            return InvalidInput("missing_garment_image", "Vui lòng chọn sản phẩm có ảnh hoặc tải ảnh trang phục lên.");
        }

        Stream? localGarmentStream = null;
        try
        {
            await using var personStream = form.PersonImage.OpenReadStream();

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
                var response = await aiService.GenerateTryOn2DAsync(
                    personStream: personStream,
                    personFileName: form.PersonImage.FileName,
                    personContentType: form.PersonImage.ContentType,
                    garmentStream: garmentStream,
                    garmentFileName: garmentFileName,
                    garmentContentType: garmentContentType,
                    garmentImageUrl: remoteGarmentUrl,
                    category: form.Category,
                    garmentName: form.GarmentName,
                    hfToken: form.HfToken,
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
                try
                {
                    await vipService.FinalizeAiQuotaAsync(userId, reservationId.Value, requestId, cancellationToken);
                    finalized = true;
                }
                catch (Exception exception) when (exception is not OperationCanceledException)
                {
                    throw new QuotaUnavailableException(exception);
                }
            }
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
        catch (Exception exception) when (exception is DbException or TimeoutException or DbUpdateException)
        {
            logger.LogError(exception, "Database failure during recommendation for user {UserId}", userId);
            result = CatalogUnavailable();
        }
        finally
        {
            if (reservationId.HasValue && !finalized)
            {
                // Request cancellation must not cancel the credit refund.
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

    private static IActionResult QuotaUnavailable() =>
        new ObjectResult(ApiResponse<object?>.Failure(
            "Không thể cập nhật lượt AI. Vui lòng thử lại sau.", "quota_unavailable"))
        { StatusCode = StatusCodes.Status503ServiceUnavailable };

    private sealed class QuotaUnavailableException(Exception innerException)
        : Exception("AI quota persistence failed.", innerException);

    private async Task<ProductFilters?> MergeDislikedExclusionsSafeAsync(
        int userId, ProductFilters? filters, CancellationToken cancellationToken)
    {
        var db = HttpContext?.RequestServices?.GetService<AppDbContext>();
        if (db is null)
        {
            return filters;
        }

        try
        {
            var ratings = await db.AiFeedback
                .AsNoTracking()
                .Where(f => f.UserId == userId && f.ItemId != null)
                .OrderByDescending(f => f.UpdatedAt)
                .ThenByDescending(f => f.Id)
                .Select(f => new
                {
                    f.Rating,
                    f.Item!.ProductId,
                    f.Item.ExternalProductCode,
                    f.Item.ProductSnapshotJson,
                    Marketplace = f.Item.ExternalProduct == null ? null : f.Item.ExternalProduct.Source
                })
                .ToListAsync(cancellationToken);

            var dislikedKeys = ratings
                .GroupBy(f => f.ProductId.HasValue
                    ? $"sql_server:{f.ProductId}"
                    : f.ProductSnapshotJson != null
                        ? $"csv:{f.ExternalProductCode}"
                        : $"external:{f.Marketplace}:{f.ExternalProductCode}")
                .Where(g => !string.IsNullOrWhiteSpace(g.Key) && g.First().Rating <= 2)
                .Select(g => g.Key)
                .ToList();

            if (dislikedKeys.Count == 0)
            {
                return filters;
            }

            var merged = new List<string>();
            var seen = new HashSet<string>(StringComparer.Ordinal);
            if (filters?.ExcludeProductKeys is { Count: > 0 })
            {
                foreach (var existing in filters.ExcludeProductKeys)
                {
                    if (!string.IsNullOrWhiteSpace(existing) && seen.Add(existing))
                    {
                        merged.Add(existing);
                    }
                }
            }

            foreach (var key in dislikedKeys)
            {
                if (seen.Add(key))
                {
                    merged.Add(key);
                }
            }

            return (filters ?? new ProductFilters()) with { ExcludeProductKeys = merged };
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException or DbException or InvalidOperationException)
        {
            logger.LogWarning(ex, "Skipping disliked-product pre-filtering due to SQL Server error for user {UserId}: {Message}", userId, ex.Message);
            return filters;
        }
    }

    private async Task<(ProductFilters? Filters, IReadOnlyList<string> ProductKeys)> MergeRecentRecommendationExclusionsSafeAsync(
        int userId, UserPreferences? preferences, ProductFilters? filters, string? bodyShape, CancellationToken cancellationToken)
    {
        var db = HttpContext?.RequestServices?.GetService<AppDbContext>();
        if (db is null)
        {
            return (filters, Array.Empty<string>());
        }

        try
        {
            const int recentRunSearchWindow = 12;
            const int matchingRunsToRotate = 2;
            var recentRuns = await db.AiRecommendationRuns
                .AsNoTracking()
                .Where(run => run.Request.UserId == userId && run.Request.Status == "completed")
                .OrderByDescending(run => run.CreatedAt)
                .ThenByDescending(run => run.Id)
                .Select(run => new { run.Id, run.PreferencesJson })
                .Take(recentRunSearchWindow)
                .ToListAsync(cancellationToken);

            var recentRunIds = recentRuns
                .Where(run => HasSameRecommendationCriteria(run.PreferencesJson, preferences, filters, bodyShape))
                .Take(matchingRunsToRotate)
                .Select(run => run.Id)
                .ToArray();

            if (recentRunIds.Length == 0)
            {
                return (filters, Array.Empty<string>());
            }

            var items = await db.AiRecommendationItems
                .AsNoTracking()
                .Where(item => recentRunIds.Contains(item.RunId))
                .Select(item => new
                {
                    item.ProductId,
                    item.ExternalProductCode,
                    IsCsv = item.ProductSnapshotJson != null,
                    Marketplace = item.ExternalProduct == null ? null : item.ExternalProduct.Source
                })
                .ToListAsync(cancellationToken);

            var recentKeys = items
                .Select(item => item.ProductId.HasValue
                    ? $"sql_server:{item.ProductId.Value}"
                    : string.IsNullOrWhiteSpace(item.ExternalProductCode)
                        ? null
                        : item.IsCsv
                            ? $"csv:{item.ExternalProductCode}"
                            : string.IsNullOrWhiteSpace(item.Marketplace)
                                ? null
                                : $"external:{item.Marketplace.Trim().ToLowerInvariant()}:{item.ExternalProductCode}")
                .Where(key => !string.IsNullOrWhiteSpace(key))
                .Cast<string>()
                .Distinct(StringComparer.Ordinal)
                .ToArray();

            if (recentKeys.Length == 0)
            {
                return (filters, Array.Empty<string>());
            }

            var merged = new List<string>();
            var seen = new HashSet<string>(StringComparer.Ordinal);
            if (filters?.ExcludeProductKeys is { Count: > 0 })
            {
                foreach (var existing in filters.ExcludeProductKeys)
                {
                    if (!string.IsNullOrWhiteSpace(existing) && seen.Add(existing))
                    {
                        merged.Add(existing);
                    }
                }
            }

            foreach (var key in recentKeys)
            {
                if (seen.Add(key))
                {
                    merged.Add(key);
                }
            }

            return ((filters ?? new ProductFilters()) with { ExcludeProductKeys = merged }, recentKeys);
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException or DbException or InvalidOperationException)
        {
            logger.LogWarning(ex, "Skipping recent-product rotation due to SQL Server error for user {UserId}: {Message}", userId, ex.Message);
            return (filters, Array.Empty<string>());
        }
    }

    private static bool HasSameRecommendationCriteria(
        string preferencesJson, UserPreferences? preferences, ProductFilters? filters, string? bodyShape)
    {
        try
        {
            using var document = JsonDocument.Parse(preferencesJson);
            if (!document.RootElement.TryGetProperty("preferences", out var savedPreferencesElement) ||
                !document.RootElement.TryGetProperty("filters", out var savedFiltersElement))
            {
                return false;
            }

            var savedPreferences = JsonSerializer.Deserialize<UserPreferences>(savedPreferencesElement.GetRawText()) ?? new UserPreferences();
            var savedFilters = JsonSerializer.Deserialize<ProductFilters>(savedFiltersElement.GetRawText()) ?? new ProductFilters();
            var currentPreferences = preferences ?? new UserPreferences();
            var currentFilters = filters ?? new ProductFilters();
            var savedBodyShape = document.RootElement.TryGetProperty("body_shape", out var savedBodyShapeElement)
                ? savedBodyShapeElement.GetString()
                : null;

            return SameValues(savedPreferences.ProductTypes, currentPreferences.ProductTypes) &&
                   SameValues(savedPreferences.Colours, currentPreferences.Colours) &&
                   SameValues(savedPreferences.Patterns, currentPreferences.Patterns) &&
                   SameValues(savedPreferences.Keywords, currentPreferences.Keywords) &&
                   SameValues(savedPreferences.Styles, currentPreferences.Styles) &&
                   SameValues(savedPreferences.Occasions, currentPreferences.Occasions) &&
                   savedFilters.MinPrice == currentFilters.MinPrice &&
                   savedFilters.MaxPrice == currentFilters.MaxPrice &&
                   SameValues(savedFilters.Categories, currentFilters.Categories) &&
                   SameValues(savedFilters.Sources, currentFilters.Sources) &&
                   (string.IsNullOrWhiteSpace(bodyShape) || bodyShape == "unknown" ||
                    string.Equals(savedBodyShape, bodyShape, StringComparison.OrdinalIgnoreCase));
        }
        catch (JsonException)
        {
            return false;
        }
    }

    private static bool SameValues(IReadOnlyList<string>? left, IReadOnlyList<string>? right)
    {
        var normalizedLeft = (left ?? Array.Empty<string>())
            .Where(value => !string.IsNullOrWhiteSpace(value))
            .Select(value => value.Trim())
            .OrderBy(value => value, StringComparer.OrdinalIgnoreCase)
            .ToArray();
        var normalizedRight = (right ?? Array.Empty<string>())
            .Where(value => !string.IsNullOrWhiteSpace(value))
            .Select(value => value.Trim())
            .OrderBy(value => value, StringComparer.OrdinalIgnoreCase)
            .ToArray();
        return normalizedLeft.SequenceEqual(normalizedRight, StringComparer.OrdinalIgnoreCase);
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

    [FromForm(Name = "top_n")]
    public int TopN { get; init; } = 3;
}

public sealed class TryOn2DForm
{
    [FromForm(Name = "personImage")]
    public IFormFile? PersonImage { get; init; }

    [FromForm(Name = "garmentImage")]
    public IFormFile? GarmentImage { get; init; }

    [FromForm(Name = "garmentImageUrl")]
    public string? GarmentImageUrl { get; init; }

    [FromForm(Name = "category")]
    public string Category { get; init; } = "auto";

    [FromForm(Name = "garmentName")]
    public string? GarmentName { get; init; }

    [FromForm(Name = "hfToken")]
    public string? HfToken { get; init; }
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
