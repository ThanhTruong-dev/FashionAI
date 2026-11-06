using System.Text.Json.Serialization;
using FashionAI.Core.Contracts.Recommendation;

namespace FashionAI.Core.Contracts.History;

public sealed record AiAnalysisHistoryItemDto(
    [property: JsonPropertyName("request_id")] int RequestId,
    [property: JsonPropertyName("created_at")] DateTime CreatedAt,
    [property: JsonPropertyName("status")] string Status,
    [property: JsonPropertyName("has_image")] bool HasImage,
    [property: JsonPropertyName("image_path")] string? ImagePath,
    [property: JsonPropertyName("model_version")] string? ModelVersion,
    [property: JsonPropertyName("predicted_shape")] string? PredictedShape,
    [property: JsonPropertyName("total_items")] int TotalItems);

public sealed record AiHistoryPageResponse(
    [property: JsonPropertyName("items")] IReadOnlyList<AiAnalysisHistoryItemDto> Items,
    [property: JsonPropertyName("page")] int Page,
    [property: JsonPropertyName("page_size")] int PageSize,
    [property: JsonPropertyName("total_count")] long TotalCount,
    [property: JsonPropertyName("has_more")] bool HasMore);

public sealed record AiRecommendationItemDetailDto(
    [property: JsonPropertyName("rank")] int Rank,
    [property: JsonPropertyName("score")] decimal Score,
    [property: JsonPropertyName("reason")] string? Reason,
    [property: JsonPropertyName("source")] string Source,
    [property: JsonPropertyName("product_id")] string ProductId,
    [property: JsonPropertyName("name")] string Name,
    [property: JsonPropertyName("price")] decimal? Price,
    [property: JsonPropertyName("currency")] string Currency,
    [property: JsonPropertyName("image_url")] string? ImageUrl,
    [property: JsonPropertyName("product_url")] string? ProductUrl,
    [property: JsonPropertyName("category")] string? Category,
    [property: JsonPropertyName("item_id")] int? ItemId = null);

public sealed record AiAnalysisHistoryDetailDto(
    [property: JsonPropertyName("request_id")] int RequestId,
    [property: JsonPropertyName("user_id")] int UserId,
    [property: JsonPropertyName("created_at")] DateTime CreatedAt,
    [property: JsonPropertyName("status")] string Status,
    [property: JsonPropertyName("has_image")] bool HasImage,
    [property: JsonPropertyName("image_path")] string? ImagePath,
    [property: JsonPropertyName("run_id")] int? RunId,
    [property: JsonPropertyName("model_version")] string? ModelVersion,
    [property: JsonPropertyName("preferences")] UserPreferences? Preferences,
    [property: JsonPropertyName("filters")] ProductFilters? Filters,
    [property: JsonPropertyName("body_shape")] string? BodyShape,
    [property: JsonPropertyName("analysis")] AnalysisResult? Analysis,
    [property: JsonPropertyName("items")] IReadOnlyList<AiRecommendationItemDetailDto> Items);

