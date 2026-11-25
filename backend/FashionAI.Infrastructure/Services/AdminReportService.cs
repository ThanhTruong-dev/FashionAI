using FashionAI.Core.DTOs.Admin;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Services;

public sealed class AdminReportService(AppDbContext dbContext) : IAdminReportService
{
    private async Task EnsureAdminAsync(int adminId, CancellationToken cancellationToken)
    {
        var isAdmin = await dbContext.UserRoles.AsNoTracking()
            .AnyAsync(ur => ur.UserId == adminId &&
                (ur.Role.Code == "admin" || ur.Role.Code == "Admin" || ur.Role.Name == "Admin" || ur.Role.Name == "Administrator"), cancellationToken);

        if (!isAdmin)
        {
            throw new UnauthorizedAccessException("Tài khoản không có quyền Admin để xử lý báo cáo.");
        }
    }

    public async Task<PagedAdminReportsResponse> GetReportsAsync(
        int adminId,
        int page,
        int pageSize,
        string? status,
        CancellationToken cancellationToken)
    {
        await EnsureAdminAsync(adminId, cancellationToken);
        if (page < 1) page = 1;
        if (pageSize is < 1 or > 100) pageSize = 10;

        var query = dbContext.Reports
            .AsNoTracking()
            .Include(r => r.Reporter)
            .Include(r => r.Post)
            .Include(r => r.Comment)
            .AsQueryable();

        if (!string.IsNullOrWhiteSpace(status))
        {
            var trimmedStatus = status.Trim().ToLowerInvariant();
            query = query.Where(r => r.Status == trimmedStatus);
        }

        var totalCount = await query.CountAsync(cancellationToken);

        var reports = await query
            .OrderByDescending(r => r.Id)
            .Skip((page - 1) * pageSize)
            .Take(pageSize)
            .ToListAsync(cancellationToken);

        var items = await MapDtosAsync(reports, cancellationToken);

        return new PagedAdminReportsResponse
        {
            Items = items,
            Page = page,
            PageSize = pageSize,
            TotalCount = totalCount
        };
    }

    public async Task<AdminReportDto?> GetReportByIdAsync(int adminId, int reportId, CancellationToken cancellationToken)
    {
        await EnsureAdminAsync(adminId, cancellationToken);

        var report = await dbContext.Reports
            .AsNoTracking()
            .Include(r => r.Reporter)
            .Include(r => r.Post)
            .Include(r => r.Comment)
            .FirstOrDefaultAsync(r => r.Id == reportId, cancellationToken);

        if (report is null) return null;

        var mapped = await MapDtosAsync([report], cancellationToken);
        return mapped[0];
    }

    public async Task<AdminReportDto?> ResolveReportAsync(
        int adminId,
        int reportId,
        ResolveReportRequest request,
        CancellationToken cancellationToken)
    {
        await EnsureAdminAsync(adminId, cancellationToken);

        var report = await dbContext.Reports
            .Include(r => r.Reporter)
            .Include(r => r.Post)
            .Include(r => r.Comment)
            .FirstOrDefaultAsync(r => r.Id == reportId, cancellationToken);

        if (report is null) return null;

        if (request.Status is not ("resolved" or "dismissed")) throw new ArgumentException("Invalid report status.");
        if (request.Action is not (null or "none" or "hide_post" or "delete_post" or "delete_comment")) throw new ArgumentException("Invalid moderation action.");
        if (request.Status == "dismissed" && request.Action is not (null or "none")) throw new ArgumentException("Dismissed reports cannot moderate content.");
        if (request.Action == "delete_comment" && report.CommentId is null || request.Action is "hide_post" or "delete_post" && report.PostId is null)
            throw new ArgumentException("Moderation action does not match the report target.");
        if (report.Status != "pending")
        {
            var existingMapped = await MapDtosAsync([report], cancellationToken);
            return existingMapped[0];
        }

        var resolutionStatus = request.Status?.Trim().ToLowerInvariant() == "dismissed" ? "dismissed" : "resolved";
        report.Status = resolutionStatus;

        var note = request.Note?.Trim() ?? string.Empty;
        if (note.Length > 2000 || (request.Action is not (null or "none") && note.Length == 0))
            throw new ArgumentException("A moderation reason is required and must not exceed 2000 characters.");
        var actionType = resolutionStatus == "dismissed" ? "report_dismissed" : "report_resolved";
        if (request.Action == "delete_comment" && report.Comment is { } comment)
        {
            comment.IsDeleted = true;
            actionType = "report_resolved_delete_comment";
        }

        // Optional post moderation action attached to report resolution
        if (report.PostId.HasValue && request.Action != null)
        {
            var post = await dbContext.Posts.FirstOrDefaultAsync(p => p.Id == report.PostId.Value, cancellationToken);
            if (post is not null)
            {
                if (request.Action.Equals("hide_post", StringComparison.OrdinalIgnoreCase))
                {
                    post.Status = "hidden";
                    actionType = "report_resolved_hide_post";
                }
                else if (request.Action.Equals("delete_post", StringComparison.OrdinalIgnoreCase))
                {
                    post.Status = "deleted";
                    actionType = "report_resolved_delete_post";
                }
            }
        }

        dbContext.AdminModerationActions.Add(new AdminModerationAction
        {
            AdminUserId = adminId,
            ReportId = report.Id,
            PostId = report.PostId,
            Action = actionType,
            Reason = !string.IsNullOrEmpty(note) ? note : $"Xử lý báo cáo #{report.Id}: {resolutionStatus}",
            CreatedAt = DateTime.UtcNow
        });

        await dbContext.SaveChangesAsync(cancellationToken);

        var resolvedMapped = await MapDtosAsync([report], cancellationToken);
        return resolvedMapped[0];
    }

    public async Task<AdminReportDto> CreateReportAsync(
        int userId,
        CreateReportRequest request,
        CancellationToken cancellationToken)
    {
        if (string.IsNullOrWhiteSpace(request.Reason))
            throw new ArgumentException("Lý do báo cáo không được để trống.");

        var targetType = request.TargetType?.Trim().ToLowerInvariant();
        int? postId = null;
        int? commentId = null;

        if (targetType == "comment")
        {
            commentId = request.TargetId;
            var commentExists = await dbContext.Comments.AsNoTracking().AnyAsync(c => c.Id == commentId.Value, cancellationToken);
            if (!commentExists)
                throw new KeyNotFoundException("Bình luận được báo cáo không tồn tại.");
        }
        else
        {
            postId = request.TargetId;
            var postExists = await dbContext.Posts.AsNoTracking().AnyAsync(p => p.Id == postId.Value, cancellationToken);
            if (!postExists)
                throw new KeyNotFoundException("Bài viết được báo cáo không tồn tại.");
        }

        var report = new Report
        {
            ReporterId = userId,
            PostId = postId,
            CommentId = commentId,
            Reason = request.Reason.Trim(),
            Status = "pending"
        };

        dbContext.Reports.Add(report);
        await dbContext.SaveChangesAsync(cancellationToken);

        var created = await dbContext.Reports
            .AsNoTracking()
            .Include(r => r.Reporter)
            .FirstAsync(r => r.Id == report.Id, cancellationToken);

        return ToDto(created);
    }

    private async Task<List<AdminReportDto>> MapDtosAsync(IReadOnlyList<Report> reports, CancellationToken cancellationToken)
    {
        if (reports.Count == 0) return [];

        var postIds = reports
            .Select(r => r.PostId ?? r.Comment?.PostId)
            .Where(id => id.HasValue)
            .Select(id => id!.Value)
            .Distinct()
            .ToList();

        var postsById = postIds.Count == 0
            ? new Dictionary<int, Post>()
            : await dbContext.Posts.AsNoTracking()
                .Where(p => postIds.Contains(p.Id))
                .ToDictionaryAsync(p => p.Id, cancellationToken);

        var imagesByPostId = postIds.Count == 0
            ? new Dictionary<int, IReadOnlyList<string>>()
            : (await dbContext.PostImages.AsNoTracking()
                .Where(img => postIds.Contains(img.PostId))
                .OrderBy(img => img.SortOrder)
                .Select(img => new { img.PostId, img.ImageUrl })
                .ToListAsync(cancellationToken))
                .GroupBy(x => x.PostId)
                .ToDictionary(g => g.Key, g => (IReadOnlyList<string>)g.Select(x => x.ImageUrl).ToList());

        var userIds = reports
            .SelectMany(r => new int?[]
            {
                r.ReporterId,
                r.Comment?.UserId,
                r.Post?.UserId,
                (r.PostId ?? r.Comment?.PostId) is int pid && postsById.TryGetValue(pid, out var parentPost) ? parentPost.UserId : null
            })
            .Where(id => id.HasValue)
            .Select(id => id!.Value)
            .Distinct()
            .ToList();

        var profilesByUserId = userIds.Count == 0
            ? new Dictionary<int, (string? DisplayName, string? AvatarUrl)>()
            : await dbContext.UserProfiles.AsNoTracking()
                .Where(p => userIds.Contains(p.UserId))
                .ToDictionaryAsync(p => p.UserId, p => (p.DisplayName, p.AvatarUrl), cancellationToken);

        return reports.Select(r =>
        {
            var resolvedPostId = r.PostId ?? r.Comment?.PostId;
            Post? post = r.Post;
            if (post is null && resolvedPostId.HasValue)
            {
                postsById.TryGetValue(resolvedPostId.Value, out post);
            }

            var authorId = r.CommentId.HasValue ? r.Comment?.UserId : post?.UserId;
            string? authorName = null;
            string? authorAvatar = null;
            if (authorId.HasValue && profilesByUserId.TryGetValue(authorId.Value, out var authorProfile))
            {
                authorName = authorProfile.DisplayName;
                authorAvatar = authorProfile.AvatarUrl;
            }

            var reporterName = profilesByUserId.TryGetValue(r.ReporterId, out var reporterProfile) && !string.IsNullOrWhiteSpace(reporterProfile.DisplayName)
                ? reporterProfile.DisplayName!
                : r.Reporter?.Username ?? $"User #{r.ReporterId}";

            var postImages = resolvedPostId.HasValue && imagesByPostId.TryGetValue(resolvedPostId.Value, out var imgs)
                ? imgs
                : [];

            var targetType = r.PostId.HasValue ? "post" : "comment";
            var targetId = r.PostId ?? r.CommentId ?? 0;
            var subject = r.PostId.HasValue ? $"Bài viết #{r.PostId.Value}" : $"Bình luận #{r.CommentId ?? 0}";
            var targetContent = r.PostId.HasValue ? post?.Caption : r.Comment?.Content;

            return new AdminReportDto
            {
                Id = r.Id,
                ReporterId = r.ReporterId,
                ReporterName = reporterName,
                ReporterEmail = r.Reporter?.Email ?? string.Empty,
                TargetType = targetType,
                TargetId = targetId,
                Reason = r.Reason,
                Status = r.Status,
                Subject = subject,
                TargetContent = targetContent,
                PostId = resolvedPostId,
                AuthorId = authorId,
                AuthorName = authorName ?? (authorId.HasValue ? $"Người dùng #{authorId.Value}" : null),
                AuthorAvatar = authorAvatar,
                PostCaption = post?.Caption,
                PostStatus = post?.Status,
                PostCreatedAt = post?.CreatedAt,
                PostImageUrls = postImages,
                CreatedAt = null
            };
        }).ToList();
    }

    private static AdminReportDto ToDto(Report r, string? targetContent = null)
    {
        var targetType = r.PostId.HasValue ? "post" : "comment";
        var targetId = r.PostId ?? r.CommentId ?? 0;
        var subject = r.PostId.HasValue ? $"Bài viết #{r.PostId.Value}" : $"Bình luận #{r.CommentId ?? 0}";

        return new AdminReportDto
        {
            Id = r.Id,
            ReporterId = r.ReporterId,
            ReporterName = r.Reporter?.Username ?? $"User #{r.ReporterId}",
            ReporterEmail = r.Reporter?.Email ?? string.Empty,
            TargetType = targetType,
            TargetId = targetId,
            Reason = r.Reason,
            Status = r.Status,
            Subject = subject,
            TargetContent = targetContent,
            PostId = r.PostId ?? r.Comment?.PostId,
            CreatedAt = null
        };
    }
}
