namespace FashionAI.Core.DTOs.Community;

public sealed class PostLikeResponse
{
    public int PostId { get; init; }
    public bool IsLiked { get; init; }
    public int TotalLikes { get; init; }
}

public sealed class PostSaveResponse
{
    public int PostId { get; init; }
    public bool IsSaved { get; init; }
}

public sealed class CommentResponse
{
    public int TotalLikes { get; init; }
    public int CommentId { get; init; }
    public int PostId { get; init; }
    public int UserId { get; init; }
    public string UserName { get; init; } = string.Empty;
    public string? UserAvatar { get; init; }
    public int? ParentCommentId { get; init; }
    public string Content { get; init; } = string.Empty;
    public DateTime CreatedAt { get; init; }
}

public sealed record CommentLikeResponse(int CommentId, bool IsLiked, int TotalLikes);

public sealed class PagedCommentsResponse
{
    public IReadOnlyList<CommentResponse> Items { get; init; } = [];
    public int Page { get; init; }
    public int PageSize { get; init; }
    public int TotalCount { get; init; }
}

public sealed class FollowResponse
{
    public int TargetUserId { get; init; }
    public bool IsFollowing { get; init; }
    public int FollowersCount { get; init; }
    public int FollowingCount { get; init; }
}

public sealed class UserFollowDto
{
    public int UserId { get; init; }
    public string DisplayName { get; init; } = string.Empty;
    public string Username { get; init; } = string.Empty;
    public string? AvatarUrl { get; init; }
    public string? Bio { get; init; }
}

public sealed class PublicMerchantProductDto
{
    public int Id { get; init; }
    public string Name { get; init; } = string.Empty;
    public decimal Price { get; init; }
    public string Currency { get; init; } = "VND";
    public string? ImageUrl { get; init; }
    public string ExternalUrl { get; init; } = string.Empty;
    public string? Marketplace { get; init; }
    public string? CategoryName { get; init; }
    public string Status { get; init; } = "active";
    public int? ActiveCampaignId { get; init; }
    public bool IsSponsored { get; init; }
}

public sealed class PublicUserProfileDto
{
    public int UserId { get; init; }
    public string DisplayName { get; init; } = string.Empty;
    public string Username { get; init; } = string.Empty;
    public string? AvatarUrl { get; init; }
    public string? Bio { get; init; }
    public bool EmailVerified { get; init; }
    public bool IsMerchant { get; init; }
    public string? ShopName { get; init; }
    public int PostsCount { get; init; }
    public int FollowersCount { get; init; }
    public int FollowingCount { get; init; }
    public IReadOnlyList<PublicMerchantProductDto> Products { get; init; } = [];
}

public sealed class UserNotificationItemDto
{
    public string Id { get; init; } = string.Empty;
    public string Type { get; init; } = string.Empty;
    public string Title { get; init; } = string.Empty;
    public string Message { get; init; } = string.Empty;
    public string? ActorName { get; init; }
    public string? ActorAvatarUrl { get; init; }
    public string TargetUrl { get; init; } = "/";
    public DateTime CreatedAt { get; init; }
}

public sealed class UserNotificationsResponse
{
    public IReadOnlyList<UserNotificationItemDto> Items { get; init; } = [];
}
