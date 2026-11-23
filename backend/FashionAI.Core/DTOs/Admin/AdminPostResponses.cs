using FashionAI.Core.DTOs.Posts;

namespace FashionAI.Core.DTOs.Admin;

public sealed class AdminPostResponse
{
    public int PostId { get; init; }
    public string Caption { get; init; } = string.Empty;
    public int AuthorId { get; init; }
    public string AuthorName { get; init; } = string.Empty;
    public string Status { get; init; } = string.Empty;
    public DateTime CreatedAt { get; init; }
    public DateTime? ModeratedAt { get; init; }
    public int? ModeratedBy { get; init; }
    public string? ModerationReason { get; init; }
    public decimal NsfwScore { get; init; }
    public decimal ToxicScore { get; init; }
    public IReadOnlyList<string> AiModerationFlags { get; init; } = [];
    public IReadOnlyList<PostImageResponse> Images { get; init; } = [];
}

public sealed class AdminPostModerationRequest
{
    [System.ComponentModel.DataAnnotations.Required, System.ComponentModel.DataAnnotations.StringLength(2000, MinimumLength = 1)]
    public string Reason { get; init; } = string.Empty;
}

public sealed class ModerationResultResponse
{
    public int PostId { get; init; }
    public string Status { get; init; } = string.Empty;
    public string Action { get; init; } = string.Empty;
    public DateTime ModeratedAt { get; init; }
    public string Message { get; init; } = string.Empty;
}

public sealed class PagedAdminPostsResponse
{
    public IReadOnlyList<AdminPostResponse> Items { get; init; } = [];
    public int Page { get; init; }
    public int PageSize { get; init; }
    public int TotalCount { get; init; }
}
