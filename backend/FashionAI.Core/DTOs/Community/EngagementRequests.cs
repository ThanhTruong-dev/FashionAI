using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs.Community;

public sealed class CreateCommentRequest
{
    [Required, StringLength(4000, MinimumLength = 1)]
    public string Content { get; init; } = string.Empty;

    public int? ParentCommentId { get; init; }

    public int? ParentId { get; init; }
}

public sealed class LikePostRequest
{
    [Range(1, int.MaxValue)]
    public int PostId { get; init; }
}

public sealed class FollowUserRequest
{
    [Range(1, int.MaxValue)]
    public int TargetUserId { get; init; }
}
