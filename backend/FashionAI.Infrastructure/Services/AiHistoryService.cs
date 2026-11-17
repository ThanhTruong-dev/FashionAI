using System.Globalization;
using System.Text.Json;
using FashionAI.Core.Contracts.History;
using FashionAI.Core.Contracts.Recommendation;
using FashionAI.Core.Entities;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace FashionAI.Infrastructure.Services;

public class AiHistoryService : IAiHistoryService
{
    private static readonly HashSet<string> AllowedImageExtensions = new(StringComparer.OrdinalIgnoreCase)
    {
        ".jpg", ".jpeg", ".png", ".webp"
    };

    private readonly AppDbContext _db;
    private readonly IHostEnvironment _environment;
    private readonly ILogger<AiHistoryService> _logger;

    public AiHistoryService(
        AppDbContext db,
        IHostEnvironment environment,
        ILogger<AiHistoryService> logger)
    {
        _db = db;
        _environment = environment;
        _logger = logger;
    }

    public async Task<string> SaveAnalysisImageAsync(
        int userId,
        Stream imageStream,
        string fileName,
        string contentType,
        CancellationToken cancellationToken = default)
    {
        if (userId <= 0)
            throw new ArgumentOutOfRangeException(nameof(userId), "User ID must be positive.");

        ArgumentNullException.ThrowIfNull(imageStream);

        var ext = Path.GetExtension(fileName).ToLowerInvariant();
        if (string.IsNullOrEmpty(ext) || !AllowedImageExtensions.Contains(ext))
            ext = ".jpg";

        // Store safely in local application directory
        var relativeFolder = Path.Combine("uploads", "analyses", userId.ToString(CultureInfo.InvariantCulture));
        var absoluteFolder = Path.Combine(_environment.ContentRootPath, relativeFolder);

        if (!Directory.Exists(absoluteFolder))
        {
            Directory.CreateDirectory(absoluteFolder);
        }

        var safeFileName = $"{Guid.NewGuid():N}{ext}";
        var absolutePath = Path.Combine(absoluteFolder, safeFileName);

        await using var targetStream = File.Create(absolutePath);
        if (imageStream.CanSeek)
        {
            imageStream.Seek(0, SeekOrigin.Begin);
        }
        await imageStream.CopyToAsync(targetStream, cancellationToken);

        // Normalize path separators to forward slash for storage
        return Path.Combine(relativeFolder, safeFileName).Replace('\\', '/');
    }

    public async Task<int> SaveRecommendationRunAsync(
        int userId,
        string? imagePath,
        UserPreferences? preferences,
        ProductFilters? filters,
        string? bodyShape,
        AiRecommendationResponse aiResponse,
        CancellationToken cancellationToken = default)
    {
        if (userId <= 0)
            throw new ArgumentOutOfRangeException(nameof(userId), "User ID must be positive.");

        ArgumentNullException.ThrowIfNull(aiResponse);

        // Verify user exists in database before saving to satisfy FK constraint
        var userExists = await _db.Users.AsNoTracking().AnyAsync(u => u.Id == userId, cancellationToken);
        if (!userExists)
        {
            _logger.LogWarning("Cannot save AI history: User ID {UserId} does not exist in database.", userId);
            throw new InvalidOperationException($"User with ID {userId} does not exist.");
        }

        await using var transaction = await _db.Database.BeginTransactionAsync(cancellationToken);
        try
        {
            // 1. Create AiAnalysisRequest
            var analysisRequest = new AiAnalysisRequest
            {
                UserId = userId,
                ImagePath = string.IsNullOrWhiteSpace(imagePath) ? "" : imagePath.Trim(),
                Status = "completed",
                CreatedAt = DateTime.UtcNow
            };
            _db.AiAnalysisRequests.Add(analysisRequest);
            await _db.SaveChangesAsync(cancellationToken);

            // 2. Prepare structured metadata snapshot for preferences_json (must satisfy ISJSON = 1)
            // Privacy protection: Do not persist raw circumferences or measurement ratios to SQL Server preferences_json
            var safeAnalysis = aiResponse.Analysis == null ? null : new
            {
                predicted_shape = aiResponse.Analysis.PredictedShape,
                confidence = aiResponse.Analysis.Confidence,
                reliability_level = aiResponse.Analysis.ReliabilityLevel,
                prediction_kind = aiResponse.Analysis.PredictionKind,
                shape_verified = false,
                confidence_is_accuracy = false,
                analysis_method = aiResponse.Analysis.AnalysisMethod,
                warnings = aiResponse.Analysis.Warnings,
                reasons = aiResponse.Analysis.Reasons
            };

            var metadataSnapshot = new
            {
                preferences = preferences ?? new UserPreferences(),
                filters = filters ?? new ProductFilters(),
                body_shape = bodyShape ?? aiResponse.BodyShape ?? "unknown",
                body_shape_source = aiResponse.BodyShapeSource ?? "unknown",
                analysis = safeAnalysis
            };

            var preferencesJson = JsonSerializer.Serialize(metadataSnapshot);

            // 3. Create AiRecommendationRun
            var recommendationRun = new AiRecommendationRun
            {
                RequestId = analysisRequest.Id,
                ModelVersion = string.IsNullOrWhiteSpace(aiResponse.EngineVersion) ? "recommendation_3.5_unified_v1" : aiResponse.EngineVersion,
                PreferencesJson = preferencesJson,
                CreatedAt = DateTime.UtcNow
            };
            _db.AiRecommendationRuns.Add(recommendationRun);
            await _db.SaveChangesAsync(cancellationToken);

            // 4. Batch resolve and create AiRecommendationItems
            if (aiResponse.Items is { Count: > 0 })
            {
                var internalProductIds = aiResponse.Items
                    .Where(i => i.Source == "sql_server")
                    .Select(i => int.TryParse(i.ProductId, out var id) ? id : 0)
                    .Where(id => id > 0)
                    .Distinct()
                    .ToList();

                var externalCodes = aiResponse.Items
                    .Where(i => i.Source == "external")
                    .Select(i => i.ProductId.Trim())
                    .Where(code => !string.IsNullOrEmpty(code))
                    .Distinct()
                    .ToList();

                var existingInternalSet = internalProductIds.Count > 0
                    ? await _db.Products.AsNoTracking()
                        .Where(p => internalProductIds.Contains(p.Id))
                        .Select(p => p.Id)
                        .ToHashSetAsync(cancellationToken)
                    : [];

                var externalProducts = externalCodes.Count > 0
                    ? await _db.ExternalProducts.AsNoTracking()
                        .Where(p => externalCodes.Contains(p.SourceProductCode))
                        .Select(p => new { p.Source, p.SourceProductCode, p.Id })
                        .ToListAsync(cancellationToken)
                    : [];
                var externalLookup = externalProducts.ToDictionary(
                    p => (p.Source.Trim().ToLowerInvariant(), p.SourceProductCode.Trim()), p => p.Id);

                var usedRanks = new HashSet<int>();
                var usedInternalIds = new HashSet<int>();
                var usedExternalIds = new HashSet<int>();

                foreach (var item in aiResponse.Items)
                {
                    if (item.Rank <= 0 || !usedRanks.Add(item.Rank))
                        continue;

                    var reason = string.IsNullOrWhiteSpace(item.Reason)
                        ? null
                        : (item.Reason.Length > 2000 ? item.Reason[..2000] : item.Reason);

                    var score = Convert.ToDecimal(item.Score, CultureInfo.InvariantCulture);

                    if (item.Source == "sql_server" &&
                        int.TryParse(item.ProductId, out var internalId) &&
                        existingInternalSet.Contains(internalId) &&
                        usedInternalIds.Add(internalId))
                    {
                        // Internal: product_id NOT NULL, external_product_id NULL, external_product_code NULL
                        _db.AiRecommendationItems.Add(new AiRecommendationItem
                        {
                            RunId = recommendationRun.Id,
                            ProductId = internalId,
                            ExternalProductId = null,
                            ExternalProductCode = null,
                            Rank = item.Rank,
                            Score = score,
                            Reason = reason
                        });
                    }
                    else if (item.Source == "external" &&
                             externalLookup.TryGetValue(((item.Marketplace ?? "").Trim().ToLowerInvariant(), item.ProductId.Trim()), out var extId) &&
                             usedExternalIds.Add(extId))
                    {
                        // External: product_id NULL, external_product_id NOT NULL
                        _db.AiRecommendationItems.Add(new AiRecommendationItem
                        {
                            RunId = recommendationRun.Id,
                            ProductId = null,
                            ExternalProductId = extId,
                            ExternalProductCode = item.ProductId.Trim(),
                            Rank = item.Rank,
                            Score = score,
                            Reason = reason
                        });
                    }
                    else if (item.Source == "csv")
                    {
                        _db.AiRecommendationItems.Add(new AiRecommendationItem
                        {
                            RunId = recommendationRun.Id, ExternalProductCode = item.ProductId,
                            ProductSnapshotJson = JsonSerializer.Serialize(item),
                            Rank = item.Rank, Score = score, Reason = reason
                        });
                    }
                }

                await _db.SaveChangesAsync(cancellationToken);
            }

            await transaction.CommitAsync(cancellationToken);
            return analysisRequest.Id;
        }
        catch (Exception ex)
        {
            await transaction.RollbackAsync(cancellationToken);
            _logger.LogError(ex, "Failed to persist AI recommendation history for user {UserId}.", userId);
            throw;
        }
    }

    public async Task<AiHistoryPageResponse> GetUserHistoryAsync(
        int userId,
        int page = 1,
        int pageSize = 20,
        CancellationToken cancellationToken = default)
    {
        if (userId <= 0)
            throw new ArgumentOutOfRangeException(nameof(userId), "User ID must be positive.");

        if (page < 1) page = 1;
        if (pageSize is < 1 or > 100) pageSize = 20;

        var baseQuery = _db.AiAnalysisRequests.AsNoTracking()
            .Where(r => r.UserId == userId);

        var totalCount = await baseQuery.LongCountAsync(cancellationToken);
        var offset = (page - 1) * pageSize;

        var requests = await baseQuery
            .OrderByDescending(r => r.CreatedAt)
            .ThenByDescending(r => r.Id)
            .Skip(offset)
            .Take(pageSize)
            .Select(r => new
            {
                r.Id,
                r.CreatedAt,
                r.Status,
                r.ImagePath,
                Run = _db.AiRecommendationRuns.Where(run => run.RequestId == r.Id)
                    .OrderByDescending(run => run.Id)
                    .Select(run => new
                    {
                        run.Id,
                        run.ModelVersion,
                        run.PreferencesJson,
                        ItemCount = _db.AiRecommendationItems.Count(item => item.RunId == run.Id)
                    })
                    .FirstOrDefault()
            })
            .ToListAsync(cancellationToken);

        var items = new List<AiAnalysisHistoryItemDto>(requests.Count);

        foreach (var req in requests)
        {
            string? predictedShape = null;
            if (req.Run?.PreferencesJson is { } json)
            {
                try
                {
                    using var doc = JsonDocument.Parse(json);
                    if (doc.RootElement.TryGetProperty("body_shape", out var shapeElem) && shapeElem.GetString() is { } s && s != "unknown")
                    {
                        predictedShape = s;
                    }
                    else if (doc.RootElement.TryGetProperty("analysis", out var analysisElem) &&
                             analysisElem.ValueKind == JsonValueKind.Object &&
                             analysisElem.TryGetProperty("predicted_shape", out var pShape) &&
                             pShape.GetString() is { } ps && ps != "unknown")
                    {
                        predictedShape = ps;
                    }
                }
                catch (JsonException)
                {
                    // Ignore JSON parsing errors for history list
                }
            }

            var hasImage = !string.IsNullOrWhiteSpace(req.ImagePath) && req.ImagePath != "none";

            items.Add(new AiAnalysisHistoryItemDto(
                RequestId: req.Id,
                CreatedAt: req.CreatedAt,
                Status: req.Status,
                HasImage: hasImage,
                ImagePath: hasImage ? $"/api/v1/recommendations/history/{req.Id}/image" : null,
                ModelVersion: req.Run?.ModelVersion,
                PredictedShape: predictedShape,
                TotalItems: req.Run?.ItemCount ?? 0));
        }

        return new AiHistoryPageResponse(
            Items: items,
            Page: page,
            PageSize: pageSize,
            TotalCount: totalCount,
            HasMore: (long)offset + pageSize < totalCount);
    }

    public async Task<AiAnalysisHistoryDetailDto?> GetHistoryDetailAsync(
        int userId,
        int requestId,
        CancellationToken cancellationToken = default)
    {
        if (userId <= 0 || requestId <= 0)
            return null;

        // Security: Filter strictly by both requestId AND userId to guarantee privacy isolation
        var request = await _db.AiAnalysisRequests.AsNoTracking()
            .Where(r => r.Id == requestId && r.UserId == userId)
            .FirstOrDefaultAsync(cancellationToken);

        if (request is null)
            return null;

        var run = await _db.AiRecommendationRuns.AsNoTracking()
            .Where(r => r.RequestId == requestId)
            .OrderByDescending(r => r.Id)
            .FirstOrDefaultAsync(cancellationToken);

        UserPreferences? preferences = null;
        ProductFilters? filters = null;
        string? bodyShape = null;
        AnalysisResult? analysis = null;

        if (run?.PreferencesJson is { } json)
        {
            try
            {
                using var doc = JsonDocument.Parse(json);
                if (doc.RootElement.TryGetProperty("preferences", out var prefElem))
                    preferences = prefElem.Deserialize<UserPreferences>();
                if (doc.RootElement.TryGetProperty("filters", out var filterElem))
                    filters = filterElem.Deserialize<ProductFilters>();
                if (doc.RootElement.TryGetProperty("body_shape", out var shapeElem))
                    bodyShape = shapeElem.GetString();
                if (doc.RootElement.TryGetProperty("analysis", out var analysisElem) && analysisElem.ValueKind == JsonValueKind.Object)
                    analysis = analysisElem.Deserialize<AnalysisResult>();
            }
            catch (JsonException ex)
            {
                _logger.LogWarning(ex, "Failed to deserialize preferences snapshot for run {RunId}", run.Id);
            }
        }

        var itemsList = new List<AiRecommendationItemDetailDto>();

        if (run != null)
        {
            var dbItems = await _db.AiRecommendationItems.AsNoTracking()
                .Where(i => i.RunId == run.Id)
                .OrderBy(i => i.Rank)
                .Select(i => new
                {
                    i.Id,
                    i.Rank,
                    i.Score,
                    i.Reason,
                    i.ProductSnapshotJson,
                    IsInternal = i.ProductId != null,
                    InternalProduct = i.Product == null ? null : new
                    {
                        i.Product.Id,
                        i.Product.Name,
                        i.Product.Price,
                        i.Product.Currency,
                        i.Product.ExternalUrl,
                        Category = i.Product.Category == null ? null : i.Product.Category.Name,
                        ImageUrl = _db.ProductImages.Where(img => img.ProductId == i.Product.Id)
                            .OrderBy(img => img.SortOrder).ThenBy(img => img.Id).Select(img => img.ImageUrl).FirstOrDefault()
                    },
                    ExternalProduct = i.ExternalProduct == null ? null : new
                    {
                        i.ExternalProduct.Id,
                        i.ExternalProduct.SourceProductCode,
                        i.ExternalProduct.Source,
                        i.ExternalProduct.Name,
                        i.ExternalProduct.Price,
                        i.ExternalProduct.Currency,
                        i.ExternalProduct.ProductUrl,
                        i.ExternalProduct.ImageUrl,
                        Category = i.ExternalProduct.Category == null ? null : i.ExternalProduct.Category.Name
                    }
                })
                .ToListAsync(cancellationToken);

            foreach (var item in dbItems)
            {
                if (item.ProductSnapshotJson is { } snapshot)
                {
                    var p = JsonSerializer.Deserialize<RankedProduct>(snapshot)!;
                    itemsList.Add(new AiRecommendationItemDetailDto(item.Rank, item.Score, item.Reason,
                        "csv", p.ProductId, p.Name, p.Price, p.Currency, p.ImageUrl, null, p.Category, item.Id));
                    continue;
                }
                if (item.IsInternal && item.InternalProduct is { } internalProd)
                {
                    itemsList.Add(new AiRecommendationItemDetailDto(
                        Rank: item.Rank,
                        Score: item.Score,
                        Reason: item.Reason,
                        Source: "sql_server",
                        ProductId: internalProd.Id.ToString(CultureInfo.InvariantCulture),
                        Name: internalProd.Name,
                        Price: internalProd.Price,
                        Currency: internalProd.Currency,
                        ImageUrl: internalProd.ImageUrl,
                        ProductUrl: internalProd.ExternalUrl,
                        Category: internalProd.Category, ItemId: item.Id));
                }
                else if (!item.IsInternal && item.ExternalProduct is { } externalProd)
                {
                    itemsList.Add(new AiRecommendationItemDetailDto(
                        Rank: item.Rank,
                        Score: item.Score,
                        Reason: item.Reason,
                        Source: "external",
                        ProductId: externalProd.SourceProductCode,
                        Name: externalProd.Name,
                        Price: externalProd.Price,
                        Currency: externalProd.Currency,
                        ImageUrl: externalProd.ImageUrl,
                        ProductUrl: externalProd.ProductUrl,
                        Category: externalProd.Category, ItemId: item.Id));
                }
            }
        }

        var hasImage = !string.IsNullOrWhiteSpace(request.ImagePath) && request.ImagePath != "none";

        return new AiAnalysisHistoryDetailDto(
            RequestId: request.Id,
            UserId: request.UserId,
            CreatedAt: request.CreatedAt,
            Status: request.Status,
            HasImage: hasImage,
            ImagePath: hasImage ? $"/api/v1/recommendations/history/{request.Id}/image" : null,
            RunId: run?.Id,
            ModelVersion: run?.ModelVersion,
            Preferences: preferences,
            Filters: filters,
            BodyShape: bodyShape,
            Analysis: analysis,
            Items: itemsList);
    }

    public Task<string?> GetHistoryImagePathAsync(
        int userId,
        int requestId,
        CancellationToken cancellationToken = default) =>
        _db.AiAnalysisRequests
            .AsNoTracking()
            .Where(request => request.Id == requestId && request.UserId == userId)
            .Select(request => request.ImagePath)
            .FirstOrDefaultAsync(cancellationToken);
}

