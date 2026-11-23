using FashionAI.Core.Abstractions;
using FashionAI.Core.DTOs.Admin;
using FashionAI.Core.DTOs.Posts;
using FashionAI.Core.Entities;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Services;

public sealed class AdminPostService(AppDbContext dbContext) : IAdminPostService
{
    private static readonly string[] SupportedStatuses = ["active", "pending_review", "rejected", "hidden", "deleted"];

    public async Task<PagedAdminPostsResponse> GetPageAsync(int adminId, string? status, int page, int pageSize, CancellationToken cancellationToken)
    {
        await EnsureAdminAsync(adminId, cancellationToken);
        var normalizedStatus = status?.Trim().ToLowerInvariant();
        if (!string.IsNullOrWhiteSpace(normalizedStatus) && !SupportedStatuses.Contains(normalizedStatus, StringComparer.Ordinal))
            throw new ModerationValidationException("Unsupported post status filter.");

        var posts = dbContext.Posts.AsNoTracking().AsQueryable();
        if (!string.IsNullOrWhiteSpace(normalizedStatus)) posts = posts.Where(post => post.Status == normalizedStatus);
        var totalCount = await posts.CountAsync(cancellationToken);
        var ids = await posts.OrderByDescending(post => normalizedStatus == "pending_review" ? post.NsfwScore + post.ToxicScore : 0m)
            .ThenByDescending(post => post.CreatedAt).ThenByDescending(post => post.Id)
            .Skip((page - 1) * pageSize).Take(pageSize).Select(post => post.Id).ToListAsync(cancellationToken);
        return new PagedAdminPostsResponse
        {
            Items = await BuildResponses(ids, true, cancellationToken),
            Page = page,
            PageSize = pageSize,
            TotalCount = totalCount
        };
    }

    public async Task<AdminPostResponse?> GetByIdAsync(int adminId, int postId, CancellationToken cancellationToken)
    {
        await EnsureAdminAsync(adminId, cancellationToken);
        var postExists = await dbContext.Posts.AsNoTracking().AnyAsync(post => post.Id == postId, cancellationToken);
        return postExists ? (await BuildResponses([postId], true, cancellationToken))[0] : null;
    }

    public Task<ModerationResultResponse?> HideAsync(int adminId, int postId, string reason, CancellationToken cancellationToken) =>
        ChangeStatusAsync(adminId, postId, ["active"], "hidden", "post_hidden", reason, "Post hidden from the community.", cancellationToken);

    public Task<ModerationResultResponse?> RestoreAsync(int adminId, int postId, CancellationToken cancellationToken) =>
        ChangeStatusAsync(adminId, postId, ["hidden"], "active", "post_restored", "Restored by administrator.", "Post restored to the community.", cancellationToken);

    public Task<ModerationResultResponse?> DeleteAsync(int adminId, int postId, string reason, CancellationToken cancellationToken) =>
        ChangeStatusAsync(adminId, postId, ["active", "hidden"], "deleted", "post_deleted", reason, "Post soft-deleted.", cancellationToken);

    public Task<ModerationResultResponse?> ReviewAsync(int adminId, int postId, bool approve, string reason, CancellationToken cancellationToken) =>
        ChangeStatusAsync(adminId, postId, ["pending_review"], approve ? "active" : "rejected",
            approve ? "approve_post" : "reject_post", reason,
            approve ? "Post approved and published." : "Post rejected.", cancellationToken);

    private async Task<ModerationResultResponse?> ChangeStatusAsync(int adminId, int postId, string[] expectedStatuses, string newStatus, string action, string reason, string message, CancellationToken cancellationToken)
    {
        await EnsureAdminAsync(adminId, cancellationToken);
        if (string.IsNullOrWhiteSpace(reason) || reason.Trim().Length > 2000)
            throw new ModerationValidationException("Reason is required and must not exceed 2000 characters.");

        await using var transaction = await dbContext.Database.BeginTransactionAsync(cancellationToken);
        var updated = await dbContext.Posts.Where(post => post.Id == postId && expectedStatuses.Contains(post.Status))
            .ExecuteUpdateAsync(setters => setters.SetProperty(post => post.Status, newStatus), cancellationToken);
        if (updated == 0)
        {
            var exists = await dbContext.Posts.AsNoTracking().AnyAsync(post => post.Id == postId, cancellationToken);
            if (!exists) return null;
            throw new ModerationStateConflictException($"The post cannot be changed from its current state to '{newStatus}'.");
        }

        var moderationTime = DateTime.UtcNow;
        dbContext.AdminModerationActions.Add(new AdminModerationAction
        {
            AdminUserId = adminId,
            PostId = postId,
            Action = action,
            Reason = reason.Trim(),
            CreatedAt = moderationTime
        });
        await dbContext.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return new ModerationResultResponse
        {
            PostId = postId,
            Status = newStatus,
            Action = action,
            ModeratedAt = moderationTime,
            Message = message
        };
    }

    private async Task<IReadOnlyList<AdminPostResponse>> BuildResponses(IReadOnlyList<int> postIds, bool includeImages, CancellationToken cancellationToken)
    {
        if (postIds.Count == 0) return [];
        var posts = await dbContext.Posts.AsNoTracking().Where(post => postIds.Contains(post.Id))
            .Select(post => new
            {
                post.Id,
                post.Caption,
                post.UserId,
                post.Status,
                post.CreatedAt,
                post.NsfwScore,
                post.ToxicScore,
                post.AiModerationFlags,
                AuthorName = dbContext.UserProfiles.Where(profile => profile.UserId == post.UserId).Select(profile => profile.DisplayName).FirstOrDefault(),
                LatestModeration = dbContext.AdminModerationActions.Where(action => action.PostId == post.Id)
                    .OrderByDescending(action => action.CreatedAt).ThenByDescending(action => action.Id)
                    .Select(action => new { action.AdminUserId, action.CreatedAt, action.Reason }).FirstOrDefault()
            }).ToListAsync(cancellationToken);
        var imagesByPost = new Dictionary<int, IReadOnlyList<PostImageResponse>>();
        if (includeImages)
        {
            var imageRows = await dbContext.PostImages.AsNoTracking().Where(image => postIds.Contains(image.PostId)).OrderBy(image => image.SortOrder)
                .Select(image => new { image.Id, image.PostId, image.ImageUrl, image.SortOrder }).ToListAsync(cancellationToken);
            imagesByPost = imageRows.GroupBy(image => image.PostId).ToDictionary(group => group.Key,
                group => (IReadOnlyList<PostImageResponse>)group.Select(image => new PostImageResponse { ImageId = image.Id, ImageUrl = image.ImageUrl, ImageIndex = image.SortOrder }).ToList());
        }
        var orderById = postIds.Select((id, index) => new { id, index }).ToDictionary(item => item.id, item => item.index);
        return posts.Select(post => new AdminPostResponse
        {
            PostId = post.Id,
            Caption = post.Caption,
            AuthorId = post.UserId,
            AuthorName = post.AuthorName ?? "FashionAI user",
            Status = post.Status,
            CreatedAt = post.CreatedAt,
            ModeratedAt = post.LatestModeration?.CreatedAt,
            ModeratedBy = post.LatestModeration?.AdminUserId,
            ModerationReason = post.LatestModeration?.Reason,
            NsfwScore = post.NsfwScore,
            ToxicScore = post.ToxicScore,
            AiModerationFlags = ParseFlags(post.AiModerationFlags),
            Images = imagesByPost.GetValueOrDefault(post.Id, [])
        }).OrderBy(post => orderById[post.PostId]).ToList();
    }

    private static IReadOnlyList<string> ParseFlags(string? flags)
    {
        if (string.IsNullOrWhiteSpace(flags)) return [];
        try { return System.Text.Json.JsonSerializer.Deserialize<string[]>(flags) ?? []; }
        catch (System.Text.Json.JsonException) { return [flags]; }
    }

    private async Task EnsureAdminAsync(int adminId, CancellationToken cancellationToken)
    {
        var isAdmin = await dbContext.Users.AsNoTracking().AnyAsync(user => user.Id == adminId && user.Status == "active" &&
            dbContext.UserRoles.Any(userRole => userRole.UserId == user.Id && userRole.Role.Code == "Admin"), cancellationToken);
        if (!isAdmin) throw new UnauthorizedAccessException("The authenticated account is not an active Admin.");
    }
}
