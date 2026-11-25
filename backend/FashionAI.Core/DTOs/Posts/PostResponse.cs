namespace FashionAI.Core.DTOs.Posts;

public sealed class PostResponse
{
    public int PostId { get; init; }
    public string Caption { get; init; } = string.Empty;
    public IReadOnlyList<PostImageResponse> Images { get; init; } = [];
    public int AuthorId { get; init; }
    public string AuthorName { get; init; } = string.Empty;
    public string AuthorUsername { get; init; } = string.Empty;
    public string? AuthorAvatar { get; init; }
    public DateTime CreatedAt { get; init; }
    public IReadOnlyList<ProductTagResponse> Tags { get; init; } = [];
    public int LikeCount { get; init; }
    public int CommentCount { get; init; }
    public bool IsSponsored { get; init; }
    public int? CampaignId { get; init; }
    public string? BoostTier { get; init; }
    public string Status { get; init; } = "active";
    public decimal NsfwScore { get; init; }
    public decimal ToxicScore { get; init; }
    public IReadOnlyList<string> AiModerationFlags { get; init; } = [];
}

public sealed class PostImageResponse
{
    public int ImageId { get; init; }
    public string ImageUrl { get; init; } = string.Empty;
    public int ImageIndex { get; init; }
}

public sealed class ProductTagResponse
{
    public int TagId { get; init; }
    public int ProductId { get; init; }
    public string ProductName { get; init; } = string.Empty;
    public string? ProductImageUrl { get; init; }
    public decimal? ProductPrice { get; init; }
    public string? ProductUrl { get; init; }
    public string? ShopName { get; init; }
    public decimal PositionX { get; init; }
    public decimal PositionY { get; init; }
    public int ImageId { get; init; }
    public int ImageIndex { get; init; }
}

public sealed class PagedPostsResponse
{
    public IReadOnlyList<PostResponse> Items { get; init; } = [];
    public int Page { get; init; }
    public int PageSize { get; init; }
    public int TotalCount { get; init; }
}
