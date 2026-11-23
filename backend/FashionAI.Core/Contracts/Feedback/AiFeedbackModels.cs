using System.Text.Json;
using System.Text.Json.Serialization;

namespace FashionAI.Core.Contracts.Feedback;

public class SubmitAiFeedbackRequest
{
    [JsonPropertyName("run_id")]
    public int RunId { get; set; }

    [JsonPropertyName("item_id")]
    public int? ItemId { get; set; }

    [JsonPropertyName("rating")]
    public int Rating { get; set; }

    [JsonPropertyName("isLiked")]
    public bool? IsLiked { get; set; }

    [JsonPropertyName("comment")]
    public string? Comment { get; set; }
}

public class UpdateAiFeedbackRequest
{
    [JsonPropertyName("rating")]
    public int? Rating { get; set; }

    [JsonPropertyName("isLiked")]
    public bool? IsLiked { get; set; }

    [JsonPropertyName("comment")]
    public string? Comment { get; set; }
}

public class AiFeedbackDto
{
    [JsonPropertyName("created_at")]
    public DateTime CreatedAt { get; set; }
    [JsonPropertyName("updated_at")]
    public DateTime UpdatedAt { get; set; }
    [JsonPropertyName("product_id")]
    public string? ProductId { get; set; }
    [JsonPropertyName("id")]
    public int Id { get; set; }

    [JsonPropertyName("user_id")]
    public int UserId { get; set; }

    [JsonPropertyName("run_id")]
    public int RunId { get; set; }

    [JsonPropertyName("item_id")]
    public int? ItemId { get; set; }

    [JsonPropertyName("rating")]
    public int Rating { get; set; }

    [JsonPropertyName("isLiked")]
    public bool? IsLiked { get; set; }

    [JsonPropertyName("comment")]
    public string? Comment { get; set; }

    [JsonPropertyName("item_name")]
    public string? ItemName { get; set; }

    [JsonPropertyName("item_image_url")]
    public string? ItemImageUrl { get; set; }
}

public class AiFeedbackPageResponse
{
    [JsonPropertyName("items")]
    public List<AiFeedbackDto> Items { get; set; } = new();

    [JsonPropertyName("page")]
    public int Page { get; set; }

    [JsonPropertyName("page_size")]
    public int PageSize { get; set; }

    [JsonPropertyName("total_count")]
    public int TotalCount { get; set; }

    [JsonPropertyName("total_pages")]
    public int TotalPages { get; set; }
}

public class RecordRecommendationEventRequest
{
    [JsonPropertyName("run_id")]
    public int RunId { get; set; }

    [JsonPropertyName("item_id")]
    public int? ItemId { get; set; }

    [JsonPropertyName("event_type")]
    public string EventType { get; set; } = "";

    [JsonPropertyName("session_id")]
    public string? SessionId { get; set; }

    [JsonPropertyName("metadata")]
    public JsonElement? Metadata { get; set; }
}

public class BatchRecordRecommendationEventsRequest
{
    [JsonPropertyName("events")]
    public List<RecordRecommendationEventRequest> Events { get; set; } = new();
}

public class RecommendationEventDto
{
    [JsonPropertyName("id")]
    public int Id { get; set; }

    [JsonPropertyName("run_id")]
    public int RunId { get; set; }

    [JsonPropertyName("item_id")]
    public int? ItemId { get; set; }

    [JsonPropertyName("user_id")]
    public int? UserId { get; set; }

    [JsonPropertyName("event_type")]
    public string EventType { get; set; } = "";

    [JsonPropertyName("session_id")]
    public string? SessionId { get; set; }

    [JsonPropertyName("metadata")]
    public JsonElement Metadata { get; set; }

    [JsonPropertyName("occurred_at")]
    public DateTime OccurredAt { get; set; }
}

public class BatchEventResultDto
{
    [JsonPropertyName("recorded_count")]
    public int RecordedCount { get; set; }
}

