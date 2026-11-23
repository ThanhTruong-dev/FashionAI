namespace FashionAI.Core.DTOs.Posts;

public sealed class PostModerationRequest
{
    public string Caption { get; init; } = string.Empty;
    public IReadOnlyList<string> ImageUrls { get; init; } = [];
}

public sealed class PostModerationResult
{
    public string Decision { get; init; } = "pending_review";
    public decimal NsfwScore { get; init; }
    public decimal ToxicScore { get; init; }
    public IReadOnlyList<string> Flags { get; init; } = [];
}
