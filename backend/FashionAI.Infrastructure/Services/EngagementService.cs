using FashionAI.Core.Abstractions;
using FashionAI.Core.DTOs.Campaigns;
using FashionAI.Core.DTOs.Community;
using FashionAI.Core.Entities;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace FashionAI.Infrastructure.Services;

public sealed class EngagementService(
    AppDbContext dbContext,
    IPostModerationClient? moderationClient = null,
    ILogger<EngagementService>? logger = null) : IEngagementService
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

        if (moderationClient is not null)
        {
            Core.DTOs.Posts.CommentModerationResult moderation;
            try
            {
                moderation = await moderationClient.ModerateCommentAsync(normalizedContent, cancellationToken);
            }
            catch (Exception ex) when (ex is not OperationCanceledException || !cancellationToken.IsCancellationRequested)
            {
                logger?.LogWarning(ex, "AI comment moderation failed for post {PostId}.", postId);
                throw new CommunityValidationException("Hệ thống AI kiểm duyệt bình luận tạm thời đang bận. Vui lòng thử lại sau giây lát.");
            }

            if (!string.Equals(moderation.Decision, "active", StringComparison.OrdinalIgnoreCase))
            {
                var reason = moderation.Flags.Count > 0
                    ? $"Bình luận không được đăng do vi phạm tiêu chuẩn cộng đồng: {string.Join("; ", moderation.Flags)}."
                    : "Bình luận chứa nội dung không phù hợp với tiêu chuẩn cộng đồng.";
                throw new CommunityValidationException(reason);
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

    public async Task<PublicUserProfileDto?> GetPublicProfileAsync(int targetUserId, CancellationToken cancellationToken)
    {
        if (targetUserId <= 0) return null;

        var user = await dbContext.Users.AsNoTracking()
            .FirstOrDefaultAsync(u => u.Id == targetUserId && u.Status == "active", cancellationToken);
        if (user is null) return null;

        var profile = await dbContext.UserProfiles.AsNoTracking()
            .FirstOrDefaultAsync(p => p.UserId == targetUserId, cancellationToken);

        var hasMerchantRole = await (
            from ur in dbContext.UserRoles.AsNoTracking()
            join r in dbContext.Roles.AsNoTracking() on ur.RoleId equals r.Id
            where ur.UserId == targetUserId && r.Name == "Merchant"
            select ur.RoleId
        ).AnyAsync(cancellationToken);

        var merchant = await dbContext.Merchants.AsNoTracking()
            .FirstOrDefaultAsync(m => m.OwnerUserId == targetUserId, cancellationToken);

        var isMerchant = hasMerchantRole || (merchant is not null &&
            (string.Equals(merchant.Status, "approved", StringComparison.OrdinalIgnoreCase) ||
             string.Equals(merchant.Status, "verified", StringComparison.OrdinalIgnoreCase) ||
             string.Equals(merchant.Status, "active", StringComparison.OrdinalIgnoreCase)));

        var postsCount = await dbContext.Posts.AsNoTracking()
            .CountAsync(p => p.UserId == targetUserId && p.Status == "active" && p.Visibility == "public", cancellationToken);
        var followersCount = await dbContext.Follows.AsNoTracking()
            .CountAsync(f => f.FollowingId == targetUserId, cancellationToken);
        var followingCount = await dbContext.Follows.AsNoTracking()
            .CountAsync(f => f.FollowerId == targetUserId, cancellationToken);

        IReadOnlyList<PublicMerchantProductDto> publicProducts = [];
        string? storeName = null;
        if (merchant is not null && merchant.Status is "verified" or "active")
        {
            storeName = await dbContext.CatalogStoreSettings.AsNoTracking().Where(settings => settings.MerchantId == merchant.Id)
                .Select(settings => settings.StoreName).SingleOrDefaultAsync(cancellationToken) ?? merchant.ShopName;
            var rawProducts = await dbContext.Products.AsNoTracking()
                .Include(p => p.Category)
                .Where(p => p.MerchantId == merchant.Id && p.IsAvailable && p.Status == "active")
                .OrderByDescending(p => p.UpdatedAt)
                .ThenByDescending(p => p.Id)
                .Take(100)
                .ToListAsync(cancellationToken);

            var productIds = rawProducts.Select(p => p.Id).ToList();
            var imagesByProductId = (await dbContext.ProductImages.AsNoTracking()
                .Where(img => productIds.Contains(img.ProductId))
                .OrderBy(img => img.SortOrder)
                .ToListAsync(cancellationToken))
                .GroupBy(img => img.ProductId)
                .ToDictionary(g => g.Key, g => g.First().ImageUrl);

            var now = DateTime.UtcNow;
            var activeCampaignLinks = productIds.Count == 0
                ? []
                : await (from cp in dbContext.CampaignProducts.AsNoTracking()
                         join c in dbContext.Campaigns.AsNoTracking() on cp.CampaignId equals c.Id
                         where productIds.Contains(cp.ProductId)
                               && c.Status == "active"
                               && c.StartAt <= now
                               && c.EndAt >= now
                         select new { cp.ProductId, CampaignId = c.Id, c.BoostTier })
                    .ToListAsync(cancellationToken);

            var activeCampaignByProduct = new Dictionary<int, int>();
            var activeRankByProduct = new Dictionary<int, int>();
            foreach (var link in activeCampaignLinks)
            {
                var rank = CampaignPricing.GetBoostRank(CampaignPricing.NormalizeBoostTier(link.BoostTier));
                if (!activeRankByProduct.TryGetValue(link.ProductId, out var bestRank) ||
                    rank > bestRank ||
                    (rank == bestRank && link.CampaignId > activeCampaignByProduct[link.ProductId]))
                {
                    activeRankByProduct[link.ProductId] = rank;
                    activeCampaignByProduct[link.ProductId] = link.CampaignId;
                }
            }

            publicProducts = rawProducts.Select(p =>
            {
                var hasCampaign = activeCampaignByProduct.TryGetValue(p.Id, out var campaignId);
                return new PublicMerchantProductDto
                {
                    Id = p.Id,
                    Name = p.Name,
                    Price = p.Price,
                    Currency = string.IsNullOrWhiteSpace(p.Currency) ? "VND" : p.Currency,
                    ImageUrl = imagesByProductId.GetValueOrDefault(p.Id),
                    ExternalUrl = p.ExternalUrl,
                    Marketplace = p.Marketplace,
                    CategoryName = p.Category?.Name,
                    Status = p.Status,
                    ActiveCampaignId = hasCampaign ? campaignId : null,
                    IsSponsored = hasCampaign,
                };
            }).ToList();
        }

        return new PublicUserProfileDto
        {
            UserId = user.Id,
            DisplayName = !string.IsNullOrWhiteSpace(profile?.DisplayName) ? profile.DisplayName : user.Username,
            Username = user.Username,
            AvatarUrl = profile?.AvatarUrl,
            Bio = profile?.Bio,
            EmailVerified = user.IsEmailVerified,
            IsMerchant = isMerchant,
            ShopName = storeName,
            PostsCount = postsCount,
            FollowersCount = followersCount,
            FollowingCount = followingCount,
            Products = publicProducts,
        };
    }

    public async Task<UserNotificationsResponse> GetUserNotificationsAsync(int userId, int limit, CancellationToken cancellationToken)
    {
        if (userId <= 0) return new UserNotificationsResponse();
        var take = Math.Clamp(limit, 1, 50);

        var likes = await (
            from like in dbContext.PostLikes.AsNoTracking()
            join post in dbContext.Posts.AsNoTracking() on like.PostId equals post.Id
            where post.UserId == userId && like.UserId != userId && post.Status == "active"
            orderby like.CreatedAt descending
            select new { like.PostId, ActorId = like.UserId, post.Caption, like.CreatedAt }
        ).Take(15).ToListAsync(cancellationToken);

        var comments = await (
            from c in dbContext.Comments.AsNoTracking()
            join post in dbContext.Posts.AsNoTracking() on c.PostId equals post.Id
            join parent in dbContext.Comments.AsNoTracking() on c.ParentId equals parent.Id into parentJoin
            from parent in parentJoin.DefaultIfEmpty()
            where !c.IsDeleted
                && c.UserId != userId
                && post.Status == "active"
                && (post.UserId == userId || (parent != null && parent.UserId == userId))
            orderby c.CreatedAt descending
            select new
            {
                c.Id,
                c.PostId,
                ActorId = c.UserId,
                c.Content,
                IsReplyToMe = parent != null && parent.UserId == userId,
                c.CreatedAt,
            }
        ).Take(15).ToListAsync(cancellationToken);

        var follows = await dbContext.Follows.AsNoTracking()
            .Where(f => f.FollowingId == userId && f.FollowerId != userId)
            .OrderByDescending(f => f.CreatedAt)
            .Select(f => new { ActorId = f.FollowerId, f.CreatedAt })
            .Take(15)
            .ToListAsync(cancellationToken);

        var payments = await dbContext.PaymentOrders.AsNoTracking()
            .Where(o => o.UserId == userId && o.Status == "Paid")
            .OrderByDescending(o => o.PaidAt ?? o.CreatedAt)
            .Select(o => new
            {
                o.Id,
                o.PackageCode,
                o.PlanName,
                o.Amount,
                o.Credits,
                OccurredAt = o.PaidAt ?? o.CreatedAt,
            })
            .Take(10)
            .ToListAsync(cancellationToken);

        var actorIds = likes.Select(x => x.ActorId)
            .Concat(comments.Select(x => x.ActorId))
            .Concat(follows.Select(x => x.ActorId))
            .Distinct()
            .ToList();

        var actorMap = actorIds.Count == 0
            ? new Dictionary<int, (string Name, string? Avatar)>()
            : await (
                from u in dbContext.Users.AsNoTracking()
                join p in dbContext.UserProfiles.AsNoTracking() on u.Id equals p.UserId into pJoin
                from p in pJoin.DefaultIfEmpty()
                where actorIds.Contains(u.Id)
                select new
                {
                    u.Id,
                    Name = p != null && !string.IsNullOrWhiteSpace(p.DisplayName) ? p.DisplayName : u.Username,
                    Avatar = p != null ? p.AvatarUrl : (string?)null,
                }
            ).ToDictionaryAsync(x => x.Id, x => (x.Name, (string?)x.Avatar), cancellationToken);

        static DateTime AsUtc(DateTime dt) =>
            dt.Kind == DateTimeKind.Utc ? dt : DateTime.SpecifyKind(dt, DateTimeKind.Utc);

        static string Clip(string? text, int max = 72)
        {
            var s = (text ?? string.Empty).Trim();
            if (s.Length <= max) return s;
            return s[..max].TrimEnd() + "…";
        }

        var items = new List<UserNotificationItemDto>();

        foreach (var like in likes)
        {
            var actor = actorMap.TryGetValue(like.ActorId, out var a) ? a : ("Người dùng FashionAI", (string?)null);
            var snippet = Clip(like.Caption);
            items.Add(new UserNotificationItemDto
            {
                Id = $"like:{like.PostId}:{like.ActorId}",
                Type = "like",
                Title = $"{actor.Item1} đã thích bài viết của bạn",
                Message = string.IsNullOrEmpty(snippet) ? "Nhấn để xem bài viết" : $"“{snippet}”",
                ActorName = actor.Item1,
                ActorAvatarUrl = actor.Item2,
                TargetUrl = $"/community/{like.PostId}",
                CreatedAt = AsUtc(like.CreatedAt),
            });
        }

        foreach (var c in comments)
        {
            var actor = actorMap.TryGetValue(c.ActorId, out var a) ? a : ("Người dùng FashionAI", (string?)null);
            var snippet = Clip(c.Content);
            items.Add(new UserNotificationItemDto
            {
                Id = $"comment:{c.Id}",
                Type = c.IsReplyToMe ? "reply" : "comment",
                Title = c.IsReplyToMe
                    ? $"{actor.Item1} đã trả lời bình luận của bạn"
                    : $"{actor.Item1} đã bình luận bài viết của bạn",
                Message = string.IsNullOrEmpty(snippet) ? "Nhấn để xem bình luận" : $"“{snippet}”",
                ActorName = actor.Item1,
                ActorAvatarUrl = actor.Item2,
                TargetUrl = $"/community/{c.PostId}",
                CreatedAt = AsUtc(c.CreatedAt),
            });
        }

        foreach (var f in follows)
        {
            var actor = actorMap.TryGetValue(f.ActorId, out var a) ? a : ("Người dùng FashionAI", (string?)null);
            items.Add(new UserNotificationItemDto
            {
                Id = $"follow:{f.ActorId}",
                Type = "follow",
                Title = $"{actor.Item1} đã bắt đầu theo dõi bạn",
                Message = "Nhấn để xem trang cá nhân",
                ActorName = actor.Item1,
                ActorAvatarUrl = actor.Item2,
                TargetUrl = $"/profile/{f.ActorId}",
                CreatedAt = AsUtc(f.CreatedAt),
            });
        }

        foreach (var p in payments)
        {
            var isCampaign = p.PackageCode.StartsWith("campaign:", StringComparison.OrdinalIgnoreCase);
            items.Add(new UserNotificationItemDto
            {
                Id = $"payment:{p.Id:N}",
                Type = "payment",
                Title = isCampaign
                    ? "Thanh toán chiến dịch tài trợ thành công"
                    : $"Nạp thành công +{p.Credits} lượt AI",
                Message = $"{p.PlanName} · {p.Amount:N0} ₫",
                ActorName = "FashionAI",
                ActorAvatarUrl = null,
                TargetUrl = isCampaign ? "/merchant/campaigns" : "/vip",
                CreatedAt = AsUtc(p.OccurredAt),
            });
        }

        var ordered = items
            .OrderByDescending(x => x.CreatedAt)
            .Take(take)
            .ToList();

        return new UserNotificationsResponse { Items = ordered };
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
