using FashionAI.Core.Abstractions;
using FashionAI.Core.DTOs.Community;
using FashionAI.Core.Entities;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Services;

public sealed class EngagementService(AppDbContext dbContext) : IEngagementService
{
    public async Task<CommentLikeResponse?> SetCommentLikeAsync(int userId, int postId, int commentId, bool? liked, CancellationToken cancellationToken)
    {
        if (!await IsPublicPostAsync(postId, cancellationToken) ||
            !await dbContext.Comments.AnyAsync(c => c.Id == commentId && c.PostId == postId && !c.IsDeleted, cancellationToken)) return null;
        await EnsureActiveUserAsync(userId, cancellationToken);
        if (liked == false)
            await dbContext.CommentLikes.Where(x => x.UserId == userId && x.CommentId == commentId).ExecuteDeleteAsync(cancellationToken);
        else if (liked == true && !await dbContext.CommentLikes.AnyAsync(x => x.UserId == userId && x.CommentId == commentId, cancellationToken))
        {
            var entry = dbContext.CommentLikes.Add(new CommentLike { UserId = userId, CommentId = commentId });
            try { await dbContext.SaveChangesAsync(cancellationToken); }
            catch (DbUpdateException ex) when (ex.InnerException is Microsoft.Data.SqlClient.SqlException { Number: 2601 or 2627 })
            { entry.State = EntityState.Detached; }
        }
        return new CommentLikeResponse(commentId,
            await dbContext.CommentLikes.AnyAsync(x => x.UserId == userId && x.CommentId == commentId, cancellationToken),
            await dbContext.CommentLikes.CountAsync(x => x.CommentId == commentId, cancellationToken));
    }
    public async Task<PostLikeResponse?> LikePostAsync(int userId, int postId, CancellationToken cancellationToken)
    {
        if (!await IsPublicPostAsync(postId, cancellationToken)) return null;
        await EnsureActiveUserAsync(userId, cancellationToken);
        dbContext.PostLikes.Add(new PostLike { PostId = postId, UserId = userId });
        try
        {
            await dbContext.SaveChangesAsync(cancellationToken);
        }
        catch (DbUpdateException)
        {
            // The composite primary key makes concurrent duplicate likes impossible.
            // Only treat a failed insert as an idempotent like when the row now exists.
            foreach (var entry in dbContext.ChangeTracker.Entries<PostLike>().Where(entry => entry.State == EntityState.Added).ToList())
                entry.State = EntityState.Detached;
            if (!await dbContext.PostLikes.AsNoTracking().AnyAsync(like => like.PostId == postId && like.UserId == userId, cancellationToken)) throw;
        }
        return await GetLikeResponseAsync(userId, postId, cancellationToken);
    }

    public async Task<PostLikeResponse?> UnlikePostAsync(int userId, int postId, CancellationToken cancellationToken)
    {
        if (!await IsPublicPostAsync(postId, cancellationToken)) return null;
        await EnsureActiveUserAsync(userId, cancellationToken);
        await dbContext.PostLikes.Where(like => like.PostId == postId && like.UserId == userId).ExecuteDeleteAsync(cancellationToken);
        return await GetLikeResponseAsync(userId, postId, cancellationToken);
    }

    public async Task<PostLikeResponse?> GetLikeStatusAsync(int userId, int postId, CancellationToken cancellationToken)
    {
        if (!await IsPublicPostAsync(postId, cancellationToken)) return null;
        await EnsureActiveUserAsync(userId, cancellationToken);
        return await GetLikeResponseAsync(userId, postId, cancellationToken);
    }

    public async Task<PostSaveResponse?> SavePostAsync(int userId, int postId, CancellationToken cancellationToken)
    {
        if (!await IsPublicPostAsync(postId, cancellationToken)) return null;
        await EnsureActiveUserAsync(userId, cancellationToken);
        dbContext.PostSaves.Add(new PostSave { PostId = postId, UserId = userId });
        try
        {
            await dbContext.SaveChangesAsync(cancellationToken);
        }
        catch (DbUpdateException)
        {
            foreach (var entry in dbContext.ChangeTracker.Entries<PostSave>().Where(entry => entry.State == EntityState.Added).ToList())
                entry.State = EntityState.Detached;
            if (!await dbContext.PostSaves.AsNoTracking().AnyAsync(save => save.PostId == postId && save.UserId == userId, cancellationToken)) throw;
        }
        return await GetSaveResponseAsync(userId, postId, cancellationToken);
    }

    public async Task<PostSaveResponse?> UnsavePostAsync(int userId, int postId, CancellationToken cancellationToken)
    {
        if (!await IsPublicPostAsync(postId, cancellationToken)) return null;
        await EnsureActiveUserAsync(userId, cancellationToken);
        await dbContext.PostSaves.Where(save => save.PostId == postId && save.UserId == userId).ExecuteDeleteAsync(cancellationToken);
        return await GetSaveResponseAsync(userId, postId, cancellationToken);
    }

    public async Task<PostSaveResponse?> GetSaveStatusAsync(int userId, int postId, CancellationToken cancellationToken)
    {
        if (!await IsPublicPostAsync(postId, cancellationToken)) return null;
        await EnsureActiveUserAsync(userId, cancellationToken);
        return await GetSaveResponseAsync(userId, postId, cancellationToken);
    }

    public async Task<IReadOnlyList<int>> GetSavedPostIdsAsync(int userId, CancellationToken cancellationToken)
    {
        await EnsureActiveUserAsync(userId, cancellationToken);
        return await dbContext.PostSaves.AsNoTracking()
            .Where(save => save.UserId == userId)
            .OrderByDescending(save => save.CreatedAt)
            .Select(save => save.PostId)
            .ToListAsync(cancellationToken);
    }

    public async Task<PagedCommentsResponse?> GetCommentsAsync(int postId, int page, int pageSize, CancellationToken cancellationToken)
    {
        if (!await IsPublicPostAsync(postId, cancellationToken)) return null;
        var comments = dbContext.Comments.AsNoTracking().Where(comment => comment.PostId == postId && !comment.IsDeleted);
        var totalCount = await comments.CountAsync(cancellationToken);
        var items = await comments.OrderByDescending(comment => comment.CreatedAt).ThenByDescending(comment => comment.Id)
            .Skip((page - 1) * pageSize).Take(pageSize)
            .Select(comment => new CommentResponse
            {
                CommentId = comment.Id,
                PostId = comment.PostId,
                UserId = comment.UserId,
                UserName = dbContext.UserProfiles.Where(profile => profile.UserId == comment.UserId).Select(profile => profile.DisplayName).FirstOrDefault() ?? "FashionAI user",
                UserAvatar = dbContext.UserProfiles.Where(profile => profile.UserId == comment.UserId).Select(profile => profile.AvatarUrl).FirstOrDefault(),
                ParentCommentId = comment.ParentId,
                Content = comment.Content,
                TotalLikes = dbContext.CommentLikes.Count(x => x.CommentId == comment.Id),
                CreatedAt = comment.CreatedAt
            }).ToListAsync(cancellationToken);
        return new PagedCommentsResponse { Items = items, Page = page, PageSize = pageSize, TotalCount = totalCount };
    }

    public async Task<CommentResponse?> AddCommentAsync(int userId, int postId, string content, int? parentCommentId, CancellationToken cancellationToken)
    {
        if (!await IsPublicPostAsync(postId, cancellationToken)) return null;
        await EnsureActiveUserAsync(userId, cancellationToken);
        var normalizedContent = content.Trim();
        if (normalizedContent.Length is < 1 or > 4000) throw new CommunityValidationException("Nội dung bình luận phải có từ 1 đến 4000 ký tự.");

        if (parentCommentId.HasValue && parentCommentId.Value > 0)
        {
            var parentExists = await dbContext.Comments
                .AsNoTracking()
                .AnyAsync(c => c.Id == parentCommentId.Value && c.PostId == postId && !c.IsDeleted, cancellationToken);
            if (!parentExists)
            {
                throw new CommunityValidationException("Bình luận gốc không tồn tại hoặc đã bị xóa.");
            }
        }

        var comment = new Comment
        {
            PostId = postId,
            UserId = userId,
            ParentId = (parentCommentId.HasValue && parentCommentId.Value > 0) ? parentCommentId.Value : null,
            Content = normalizedContent
        };
        dbContext.Comments.Add(comment);
        await dbContext.SaveChangesAsync(cancellationToken);

        var profile = await dbContext.UserProfiles.AsNoTracking()
            .Where(p => p.UserId == userId)
            .Select(p => new { p.DisplayName, p.AvatarUrl })
            .FirstOrDefaultAsync(cancellationToken);

        return new CommentResponse
        {
            CommentId = comment.Id,
            PostId = postId,
            UserId = userId,
            UserName = profile?.DisplayName ?? "FashionAI user",
            UserAvatar = profile?.AvatarUrl,
            ParentCommentId = comment.ParentId,
            Content = comment.Content,
            CreatedAt = comment.CreatedAt
        };
    }

    public async Task<CommunityActionResult> DeleteCommentAsync(int userId, bool isAdmin, int postId, int commentId, CancellationToken cancellationToken)
    {
        var comment = await (from item in dbContext.Comments
                             join post in dbContext.Posts on item.PostId equals post.Id
                             where item.Id == commentId && item.PostId == postId && !item.IsDeleted && post.Status == "active" && post.Visibility == "public"
                             select new { Comment = item, OwnerId = post.UserId }).FirstOrDefaultAsync(cancellationToken);
        if (comment is null) return new CommunityActionResult(false, false);
        if (!isAdmin && comment.Comment.UserId != userId) return new CommunityActionResult(true, true);
        comment.Comment.IsDeleted = true;
        await dbContext.SaveChangesAsync(cancellationToken);
        return new CommunityActionResult(true, false);
    }

    public Task<FollowResponse> FollowAsync(int userId, int targetUserId, CancellationToken cancellationToken) =>
        ChangeFollowAsync(userId, targetUserId, true, cancellationToken);

    public Task<FollowResponse> UnfollowAsync(int userId, int targetUserId, CancellationToken cancellationToken) =>
        ChangeFollowAsync(userId, targetUserId, false, cancellationToken);

    public async Task<FollowResponse?> GetFollowStatusAsync(int userId, int targetUserId, CancellationToken cancellationToken)
    {
        await EnsureActiveUserAsync(userId, cancellationToken);
        if (!await IsActiveUserAsync(targetUserId, cancellationToken)) return null;
        return await GetFollowResponseAsync(userId, targetUserId, cancellationToken);
    }

    public async Task<IReadOnlyList<UserFollowDto>> GetFollowersAsync(int targetUserId, CancellationToken cancellationToken)
    {
        return await (from follow in dbContext.Follows.AsNoTracking()
                      join user in dbContext.Users on follow.FollowerId equals user.Id
                      where follow.FollowingId == targetUserId && user.Status == "active"
                      let profile = dbContext.UserProfiles.FirstOrDefault(p => p.UserId == user.Id)
                      select new UserFollowDto
                      {
                          UserId = user.Id,
                          Username = user.Username,
                          DisplayName = profile != null ? profile.DisplayName : user.Username,
                          AvatarUrl = profile != null ? profile.AvatarUrl : null,
                          Bio = profile != null ? profile.Bio : null
                      }).ToListAsync(cancellationToken);
    }

    public async Task<IReadOnlyList<UserFollowDto>> GetFollowingAsync(int userId, CancellationToken cancellationToken)
    {
        return await (from follow in dbContext.Follows.AsNoTracking()
                      join user in dbContext.Users on follow.FollowingId equals user.Id
                      where follow.FollowerId == userId && user.Status == "active"
                      let profile = dbContext.UserProfiles.FirstOrDefault(p => p.UserId == user.Id)
                      select new UserFollowDto
                      {
                          UserId = user.Id,
                          Username = user.Username,
                          DisplayName = profile != null ? profile.DisplayName : user.Username,
                          AvatarUrl = profile != null ? profile.AvatarUrl : null,
                          Bio = profile != null ? profile.Bio : null
                      }).ToListAsync(cancellationToken);
    }

    private async Task<FollowResponse> ChangeFollowAsync(int userId, int targetUserId, bool follow, CancellationToken cancellationToken)
    {
        if (targetUserId <= 0) throw new CommunityValidationException("Mã người dùng không hợp lệ.");
        if (userId == targetUserId) throw new CommunityValidationException("Bạn không thể tự theo dõi chính mình.");
        await EnsureActiveUserAsync(userId, cancellationToken);
        if (!await IsActiveUserAsync(targetUserId, cancellationToken)) throw new KeyNotFoundException("Tài khoản người dùng không tồn tại hoặc đã bị khóa.");

        if (follow)
        {
            dbContext.Follows.Add(new Follow { FollowerId = userId, FollowingId = targetUserId });
            try
            {
                await dbContext.SaveChangesAsync(cancellationToken);
            }
            catch (DbUpdateException)
            {
                foreach (var entry in dbContext.ChangeTracker.Entries<Follow>().Where(entry => entry.State == EntityState.Added).ToList())
                    entry.State = EntityState.Detached;
                if (!await dbContext.Follows.AsNoTracking().AnyAsync(item => item.FollowerId == userId && item.FollowingId == targetUserId, cancellationToken)) throw;
            }
        }
        else
        {
            await dbContext.Follows.Where(item => item.FollowerId == userId && item.FollowingId == targetUserId).ExecuteDeleteAsync(cancellationToken);
        }
        return await GetFollowResponseAsync(userId, targetUserId, cancellationToken);
    }

    private async Task<PostLikeResponse> GetLikeResponseAsync(int userId, int postId, CancellationToken cancellationToken)
    {
        var isLiked = await dbContext.PostLikes.AsNoTracking().AnyAsync(like => like.PostId == postId && like.UserId == userId, cancellationToken);
        var totalLikes = await dbContext.PostLikes.AsNoTracking().CountAsync(like => like.PostId == postId, cancellationToken);
        return new PostLikeResponse { PostId = postId, IsLiked = isLiked, TotalLikes = totalLikes };
    }

    private async Task<PostSaveResponse> GetSaveResponseAsync(int userId, int postId, CancellationToken cancellationToken)
    {
        var isSaved = await dbContext.PostSaves.AsNoTracking().AnyAsync(save => save.PostId == postId && save.UserId == userId, cancellationToken);
        return new PostSaveResponse { PostId = postId, IsSaved = isSaved };
    }

    private async Task<FollowResponse> GetFollowResponseAsync(int userId, int targetUserId, CancellationToken cancellationToken)
    {
        var isFollowing = await dbContext.Follows.AsNoTracking().AnyAsync(item => item.FollowerId == userId && item.FollowingId == targetUserId, cancellationToken);
        var followersCount = await dbContext.Follows.AsNoTracking().CountAsync(item => item.FollowingId == targetUserId, cancellationToken);
        var followingCount = await dbContext.Follows.AsNoTracking().CountAsync(item => item.FollowerId == targetUserId, cancellationToken);
        return new FollowResponse { TargetUserId = targetUserId, IsFollowing = isFollowing, FollowersCount = followersCount, FollowingCount = followingCount };
    }

    private Task<bool> IsPublicPostAsync(int postId, CancellationToken cancellationToken) =>
        dbContext.Posts.AsNoTracking().AnyAsync(post => post.Id == postId && post.Status == "active" && post.Visibility == "public", cancellationToken);

    private Task<bool> IsActiveUserAsync(int userId, CancellationToken cancellationToken) =>
        dbContext.Users.AsNoTracking().AnyAsync(user => user.Id == userId && user.Status == "active", cancellationToken);

    private async Task EnsureActiveUserAsync(int userId, CancellationToken cancellationToken)
    {
        if (!await IsActiveUserAsync(userId, cancellationToken)) throw new UnauthorizedAccessException("The authenticated account is unavailable.");
    }
}
