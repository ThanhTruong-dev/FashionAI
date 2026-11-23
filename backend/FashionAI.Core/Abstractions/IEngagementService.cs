using FashionAI.Core.DTOs.Community;

namespace FashionAI.Core.Abstractions;

public interface IEngagementService
{
    Task<CommentLikeResponse?> SetCommentLikeAsync(int userId, int postId, int commentId, bool? liked, CancellationToken cancellationToken);
    Task<PostLikeResponse?> LikePostAsync(int userId, int postId, CancellationToken cancellationToken);
    Task<PostLikeResponse?> UnlikePostAsync(int userId, int postId, CancellationToken cancellationToken);
    Task<PostLikeResponse?> GetLikeStatusAsync(int userId, int postId, CancellationToken cancellationToken);
    Task<PostSaveResponse?> SavePostAsync(int userId, int postId, CancellationToken cancellationToken);
    Task<PostSaveResponse?> UnsavePostAsync(int userId, int postId, CancellationToken cancellationToken);
    Task<PostSaveResponse?> GetSaveStatusAsync(int userId, int postId, CancellationToken cancellationToken);
    Task<IReadOnlyList<int>> GetSavedPostIdsAsync(int userId, CancellationToken cancellationToken);
    Task<PagedCommentsResponse?> GetCommentsAsync(int postId, int page, int pageSize, CancellationToken cancellationToken);
    Task<CommentResponse?> AddCommentAsync(int userId, int postId, string content, int? parentCommentId, CancellationToken cancellationToken);
    Task<CommunityActionResult> DeleteCommentAsync(int userId, bool isAdmin, int postId, int commentId, CancellationToken cancellationToken);
    Task<FollowResponse> FollowAsync(int userId, int targetUserId, CancellationToken cancellationToken);
    Task<FollowResponse> UnfollowAsync(int userId, int targetUserId, CancellationToken cancellationToken);
    Task<FollowResponse?> GetFollowStatusAsync(int userId, int targetUserId, CancellationToken cancellationToken);
    Task<IReadOnlyList<UserFollowDto>> GetFollowersAsync(int targetUserId, CancellationToken cancellationToken);
    Task<IReadOnlyList<UserFollowDto>> GetFollowingAsync(int userId, CancellationToken cancellationToken);
    Task<PublicUserProfileDto?> GetPublicProfileAsync(int targetUserId, CancellationToken cancellationToken);
    Task<UserNotificationsResponse> GetUserNotificationsAsync(int userId, int limit, CancellationToken cancellationToken);
}

public sealed record CommunityActionResult(bool Found, bool Forbidden);
public sealed class CommunityValidationException(string message) : Exception(message);
