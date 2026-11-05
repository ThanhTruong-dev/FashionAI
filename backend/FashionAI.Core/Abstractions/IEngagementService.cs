using FashionAI.Core.DTOs.Community;

namespace FashionAI.Core.Abstractions;

public interface IEngagementService
{
    Task<PostLikeResponse?> LikePostAsync(int userId, int postId, CancellationToken cancellationToken);
    Task<PostLikeResponse?> UnlikePostAsync(int userId, int postId, CancellationToken cancellationToken);
    Task<PostLikeResponse?> GetLikeStatusAsync(int userId, int postId, CancellationToken cancellationToken);
    Task<PagedCommentsResponse?> GetCommentsAsync(int postId, int page, int pageSize, CancellationToken cancellationToken);
    Task<CommentResponse?> AddCommentAsync(int userId, int postId, string content, CancellationToken cancellationToken);
    Task<CommunityActionResult> DeleteCommentAsync(int userId, bool isAdmin, int postId, int commentId, CancellationToken cancellationToken);
    Task<FollowResponse> FollowAsync(int userId, int targetUserId, CancellationToken cancellationToken);
    Task<FollowResponse> UnfollowAsync(int userId, int targetUserId, CancellationToken cancellationToken);
    Task<FollowResponse?> GetFollowStatusAsync(int userId, int targetUserId, CancellationToken cancellationToken);
}

public sealed record CommunityActionResult(bool Found, bool Forbidden);
public sealed class CommunityValidationException(string message) : Exception(message);
