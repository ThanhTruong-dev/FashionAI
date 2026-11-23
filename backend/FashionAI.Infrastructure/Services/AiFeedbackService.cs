using System.Text.Json;
using FashionAI.Core.Entities;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Services;

public class AiFeedbackService : IAiFeedbackService
{
    private static readonly HashSet<string> AllowedEventTypes = new(StringComparer.OrdinalIgnoreCase)
    {
        "impression", "click", "save", "dismiss", "purchase"
    };

    private readonly AppDbContext _dbContext;
    private readonly ILogger<AiFeedbackService> _logger;

    public AiFeedbackService(AppDbContext dbContext, ILogger<AiFeedbackService> logger)
    {
        _dbContext = dbContext;
        _logger = logger;
    }

    public async Task<AiFeedbackDto> SubmitFeedbackAsync(
        int userId,
        SubmitAiFeedbackRequest request,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(request);

        if (request.IsLiked.HasValue)
        {
            request.Rating = request.IsLiked.Value ? 5 : 1;
        }
        else
        {
            if (request.Rating is < 1 or > 5)
            {
                throw new ArgumentOutOfRangeException(nameof(request.Rating), "Rating must be between 1 and 5.");
            }
            request.IsLiked = request.Rating >= 4;
            request.Rating = request.IsLiked.Value ? 5 : 1;
        }

        if (request.RunId <= 0)
        {
            throw new ArgumentOutOfRangeException(nameof(request.RunId), "RunId must be a positive integer.");
        }

        // 1. Verify recommendation run belongs to user
        var run = await _dbContext.AiRecommendationRuns
            .Include(r => r.Request)
            .FirstOrDefaultAsync(r => r.Id == request.RunId, cancellationToken);

        if (run == null || run.Request.UserId != userId)
        {
            throw new KeyNotFoundException($"Recommendation run {request.RunId} not found or does not belong to the user.");
        }

        // 2. If item_id is provided, verify it belongs to this recommendation run
        if (request.ItemId.HasValue)
        {
            var itemExists = await _dbContext.AiRecommendationItems
                .AnyAsync(i => i.Id == request.ItemId.Value && i.RunId == request.RunId, cancellationToken);

            if (!itemExists)
            {
                throw new ArgumentException($"Item {request.ItemId.Value} does not belong to recommendation run {request.RunId}.");
            }
        }

        var comment = request.Comment?.Trim();
        if (comment != null && comment.Length > 2000)
        {
            comment = comment[..2000];
        }

        // 3. Prevent duplicates: update existing feedback for (userId, runId, itemId) if already rated
        var existingFeedback = await _dbContext.AiFeedback
            .FirstOrDefaultAsync(f => f.UserId == userId && f.RunId == request.RunId && f.ItemId == request.ItemId, cancellationToken);

        if (existingFeedback != null)
        {
            existingFeedback.Rating = request.Rating;
            existingFeedback.IsLiked = request.IsLiked;
            existingFeedback.Comment = comment;
            existingFeedback.UpdatedAt = DateTime.UtcNow;

            await _dbContext.SaveChangesAsync(cancellationToken);
            _logger.LogInformation("Updated existing feedback {FeedbackId} for user {UserId}, run {RunId}, item {ItemId}.",
                existingFeedback.Id, userId, request.RunId, request.ItemId);

            return await BuildFeedbackDtoAsync(existingFeedback, cancellationToken);
        }

        // 4. Create new feedback
        var feedback = new AiFeedback
        {
            UserId = userId,
            RunId = request.RunId,
            ItemId = request.ItemId,
            Rating = request.Rating,
            IsLiked = request.IsLiked,
            Comment = comment
        };

        _dbContext.AiFeedback.Add(feedback);
        try { await _dbContext.SaveChangesAsync(cancellationToken); }
        catch (DbUpdateException ex) when (ex.InnerException is Microsoft.Data.SqlClient.SqlException { Number: 2601 or 2627 })
        {
            _dbContext.Entry(feedback).State = EntityState.Detached;
            return await SubmitFeedbackAsync(userId, request, cancellationToken);
        }

        _logger.LogInformation("Created feedback {FeedbackId} for user {UserId}, run {RunId}, item {ItemId}.",
            feedback.Id, userId, request.RunId, request.ItemId);

        return await BuildFeedbackDtoAsync(feedback, cancellationToken);
    }

    public async Task<AiFeedbackPageResponse> GetUserFeedbackAsync(
        int userId,
        int? runId = null,
        int page = 1,
        int pageSize = 20,
        CancellationToken cancellationToken = default)
    {
        if (page < 1) page = 1;
        if (pageSize is < 1 or > 100) pageSize = 20;

        var query = _dbContext.AiFeedback
            .AsNoTracking()
            .Include(f => f.Item)
            .Where(f => f.UserId == userId);

        if (runId.HasValue && runId.Value > 0)
        {
            query = query.Where(f => f.RunId == runId.Value);
        }

        var totalCount = await query.CountAsync(cancellationToken);

        var feedbacks = await query
            .OrderByDescending(f => f.Id)
            .Skip((page - 1) * pageSize)
            .Take(pageSize)
            .ToListAsync(cancellationToken);

        var itemIds = feedbacks
            .Where(f => f.ItemId.HasValue)
            .Select(f => f.ItemId!.Value)
            .Distinct()
            .ToList();

        var itemDetailsMap = itemIds.Count > 0
            ? await LoadItemDetailsMapAsync(itemIds, cancellationToken)
            : new Dictionary<int, (string? Name, string? ImageUrl)>();

        var dtos = feedbacks.Select(f =>
        {
            string? itemName = null;
            string? itemImageUrl = null;

            if (f.ItemId.HasValue && itemDetailsMap.TryGetValue(f.ItemId.Value, out var itemInfo))
            {
                itemName = itemInfo.Name;
                itemImageUrl = itemInfo.ImageUrl;
            }

            return new AiFeedbackDto
            {
                Id = f.Id,
                UserId = f.UserId,
                RunId = f.RunId,
                ItemId = f.ItemId,
                Rating = f.Rating,
                IsLiked = f.IsLiked ?? (f.Rating >= 4),
                Comment = f.Comment,
                CreatedAt = f.CreatedAt,
                UpdatedAt = f.UpdatedAt,
                ProductId = f.Item?.ProductId?.ToString() ?? f.Item?.ExternalProductCode,
                ItemName = itemName,
                ItemImageUrl = itemImageUrl
            };
        }).ToList();

        return new AiFeedbackPageResponse
        {
            Items = dtos,
            Page = page,
            PageSize = pageSize,
            TotalCount = totalCount,
            TotalPages = (int)Math.Ceiling((double)totalCount / pageSize)
        };
    }

    public async Task<AiFeedbackDto?> GetFeedbackDetailAsync(
        int userId,
        int feedbackId,
        CancellationToken cancellationToken = default)
    {
        var feedback = await _dbContext.AiFeedback
            .AsNoTracking()
            .FirstOrDefaultAsync(f => f.Id == feedbackId && f.UserId == userId, cancellationToken);

        if (feedback == null) return null;

        return await BuildFeedbackDtoAsync(feedback, cancellationToken);
    }

    public async Task<AiFeedbackDto?> UpdateFeedbackAsync(
        int userId,
        int feedbackId,
        UpdateAiFeedbackRequest request,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(request);

        var feedback = await _dbContext.AiFeedback
            .FirstOrDefaultAsync(f => f.Id == feedbackId && f.UserId == userId, cancellationToken);

        if (feedback == null) return null;

        if (request.IsLiked.HasValue)
        {
            feedback.IsLiked = request.IsLiked.Value;
            feedback.Rating = request.IsLiked.Value ? 5 : 1;
        }
        else if (request.Rating.HasValue)
        {
            if (request.Rating.Value is < 1 or > 5)
            {
                throw new ArgumentOutOfRangeException(nameof(request.Rating), "Rating must be between 1 and 5.");
            }
            feedback.IsLiked = request.Rating.Value >= 4;
            feedback.Rating = feedback.IsLiked.Value ? 5 : 1;
        }

        if (request.Comment != null)
        {
            var comment = request.Comment.Trim();
            if (comment.Length > 2000) comment = comment[..2000];
            feedback.Comment = comment;
        }

        feedback.UpdatedAt = DateTime.UtcNow;
        await _dbContext.SaveChangesAsync(cancellationToken);
        _logger.LogInformation("Updated feedback {FeedbackId} for user {UserId}.", feedbackId, userId);

        return await BuildFeedbackDtoAsync(feedback, cancellationToken);
    }

    public async Task<bool> DeleteFeedbackAsync(
        int userId,
        int feedbackId,
        CancellationToken cancellationToken = default)
    {
        var feedback = await _dbContext.AiFeedback
            .FirstOrDefaultAsync(f => f.Id == feedbackId && f.UserId == userId, cancellationToken);

        if (feedback == null) return false;

        _dbContext.AiFeedback.Remove(feedback);
        await _dbContext.SaveChangesAsync(cancellationToken);

        _logger.LogInformation("Deleted feedback {FeedbackId} for user {UserId}.", feedbackId, userId);
        return true;
    }

    public async Task<RecommendationEventDto> RecordEventAsync(
        int? userId,
        RecordRecommendationEventRequest request,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(request);

        ValidateEventRequest(request);

        // Verify run exists
        var runExists = await _dbContext.AiRecommendationRuns
            .AnyAsync(r => r.Id == request.RunId, cancellationToken);

        if (!runExists)
        {
            throw new KeyNotFoundException($"Recommendation run {request.RunId} does not exist.");
        }

        // Verify item belongs to run if item_id is provided
        if (request.ItemId.HasValue)
        {
            var itemExists = await _dbContext.AiRecommendationItems
                .AnyAsync(i => i.Id == request.ItemId.Value && i.RunId == request.RunId, cancellationToken);

            if (!itemExists)
            {
                throw new ArgumentException($"Item {request.ItemId.Value} does not belong to recommendation run {request.RunId}.");
            }
        }

        var metadataJson = NormalizeMetadataJson(request.Metadata);

        var evt = new AiRecommendationEvent
        {
            RunId = request.RunId,
            ItemId = request.ItemId,
            UserId = userId,
            EventType = request.EventType.ToLowerInvariant(),
            SessionId = request.SessionId?.Trim(),
            MetadataJson = metadataJson,
            OccurredAt = DateTime.UtcNow
        };

        _dbContext.AiRecommendationEvents.Add(evt);
        await _dbContext.SaveChangesAsync(cancellationToken);

        _logger.LogInformation("Recorded recommendation event {EventType} for run {RunId}, item {ItemId}, user {UserId}.",
            evt.EventType, evt.RunId, evt.ItemId, userId);

        return new RecommendationEventDto
        {
            Id = evt.Id,
            RunId = evt.RunId,
            ItemId = evt.ItemId,
            UserId = evt.UserId,
            EventType = evt.EventType,
            SessionId = evt.SessionId,
            Metadata = JsonDocument.Parse(evt.MetadataJson).RootElement.Clone(),
            OccurredAt = evt.OccurredAt
        };
    }

    public async Task<BatchEventResultDto> RecordBatchEventsAsync(
        int? userId,
        BatchRecordRecommendationEventsRequest request,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(request);

        if (request.Events == null || request.Events.Count == 0)
        {
            return new BatchEventResultDto { RecordedCount = 0 };
        }

        var runIds = request.Events.Select(e => e.RunId).Distinct().ToList();
        var existingRunIds = await _dbContext.AiRecommendationRuns
            .Where(r => runIds.Contains(r.Id))
            .Select(r => r.Id)
            .ToHashSetAsync(cancellationToken);

        var itemIds = request.Events
            .Where(e => e.ItemId.HasValue)
            .Select(e => e.ItemId!.Value)
            .Distinct()
            .ToList();

        var existingItemMap = itemIds.Count > 0
            ? await _dbContext.AiRecommendationItems
                .Where(i => itemIds.Contains(i.Id))
                .Select(i => new { i.Id, i.RunId })
                .ToDictionaryAsync(i => i.Id, i => i.RunId, cancellationToken)
            : new Dictionary<int, int>();

        var entities = new List<AiRecommendationEvent>(request.Events.Count);

        foreach (var evtReq in request.Events)
        {
            ValidateEventRequest(evtReq);

            if (!existingRunIds.Contains(evtReq.RunId))
            {
                throw new KeyNotFoundException($"Recommendation run {evtReq.RunId} does not exist.");
            }

            if (evtReq.ItemId.HasValue)
            {
                if (!existingItemMap.TryGetValue(evtReq.ItemId.Value, out var matchedRunId) || matchedRunId != evtReq.RunId)
                {
                    throw new ArgumentException($"Item {evtReq.ItemId.Value} does not belong to recommendation run {evtReq.RunId}.");
                }
            }

            entities.Add(new AiRecommendationEvent
            {
                RunId = evtReq.RunId,
                ItemId = evtReq.ItemId,
                UserId = userId,
                EventType = evtReq.EventType.ToLowerInvariant(),
                SessionId = evtReq.SessionId?.Trim(),
                MetadataJson = NormalizeMetadataJson(evtReq.Metadata),
                OccurredAt = DateTime.UtcNow
            });
        }

        _dbContext.AiRecommendationEvents.AddRange(entities);
        await _dbContext.SaveChangesAsync(cancellationToken);

        _logger.LogInformation("Recorded {Count} recommendation events in batch.", entities.Count);

        return new BatchEventResultDto { RecordedCount = entities.Count };
    }

    private static void ValidateEventRequest(RecordRecommendationEventRequest request)
    {
        if (string.IsNullOrWhiteSpace(request.EventType) || !AllowedEventTypes.Contains(request.EventType.Trim()))
        {
            throw new ArgumentException($"Invalid event type '{request.EventType}'. Allowed values: {string.Join(", ", AllowedEventTypes)}");
        }

        var isImpression = string.Equals(request.EventType.Trim(), "impression", StringComparison.OrdinalIgnoreCase);
        if (!isImpression && !request.ItemId.HasValue)
        {
            throw new ArgumentException($"item_id is required for event type '{request.EventType}'.");
        }
    }

    private static string NormalizeMetadataJson(JsonElement? metadata)
    {
        if (!metadata.HasValue || metadata.Value.ValueKind is JsonValueKind.Null or JsonValueKind.Undefined)
        {
            return "{}";
        }

        var json = metadata.Value.GetRawText();
        try
        {
            using var doc = JsonDocument.Parse(json);
            return json;
        }
        catch
        {
            return "{}";
        }
    }

    private async Task<AiFeedbackDto> BuildFeedbackDtoAsync(AiFeedback feedback, CancellationToken cancellationToken)
    {
        string? itemName = null;
        string? itemImageUrl = null;

        if (feedback.ItemId.HasValue)
        {
            var map = await LoadItemDetailsMapAsync([feedback.ItemId.Value], cancellationToken);
            if (map.TryGetValue(feedback.ItemId.Value, out var info))
            {
                itemName = info.Name;
                itemImageUrl = info.ImageUrl;
            }
        }

        return new AiFeedbackDto
        {
            Id = feedback.Id,
            UserId = feedback.UserId,
            RunId = feedback.RunId,
            ItemId = feedback.ItemId,
            Rating = feedback.Rating,
            IsLiked = feedback.IsLiked ?? (feedback.Rating >= 4),
            Comment = feedback.Comment,
            CreatedAt = feedback.CreatedAt,
            UpdatedAt = feedback.UpdatedAt,
            ProductId = feedback.ItemId.HasValue ? await _dbContext.AiRecommendationItems.Where(i => i.Id == feedback.ItemId).Select(i => i.ProductId.HasValue ? i.ProductId.Value.ToString() : i.ExternalProductCode).FirstOrDefaultAsync(cancellationToken) : null,
            ItemName = itemName,
            ItemImageUrl = itemImageUrl
        };
    }

    private async Task<Dictionary<int, (string? Name, string? ImageUrl)>> LoadItemDetailsMapAsync(
        List<int> itemIds,
        CancellationToken cancellationToken)
    {
        var items = await _dbContext.AiRecommendationItems.AsNoTracking()
            .Where(i => itemIds.Contains(i.Id))
            .Select(i => new
            {
                i.Id,
                i.ProductSnapshotJson,
                InternalName = i.Product == null ? null : i.Product.Name,
                InternalImage = i.Product == null ? null : _dbContext.ProductImages
                    .Where(img => img.ProductId == i.Product.Id)
                    .OrderBy(img => img.SortOrder).ThenBy(img => img.Id)
                    .Select(img => img.ImageUrl)
                    .FirstOrDefault(),
                ExternalName = i.ExternalProduct == null ? null : i.ExternalProduct.Name,
                ExternalImage = i.ExternalProduct == null ? null : i.ExternalProduct.ImageUrl
            })
            .ToListAsync(cancellationToken);

        var result = new Dictionary<int, (string? Name, string? ImageUrl)>(items.Count);
        foreach (var item in items)
        {
            var name = item.InternalName ?? item.ExternalName;
            var imageUrl = item.InternalImage ?? item.ExternalImage;
            if (item.ProductSnapshotJson is { } snapshot)
            {
                using var doc = JsonDocument.Parse(snapshot);
                name = doc.RootElement.GetProperty("name").GetString();
                imageUrl = doc.RootElement.GetProperty("image_url").GetString();
            }
            result[item.Id] = (name, imageUrl);
        }

        return result;
    }
}

