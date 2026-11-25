namespace FashionAI.Core.DTOs.Admin;

public sealed class AdminReportDto
{
    public int Id { get; init; }
    public int ReporterId { get; init; }
    public string ReporterName { get; init; } = string.Empty;
    public string ReporterEmail { get; init; } = string.Empty;
    public string TargetType { get; init; } = "post";
    public int TargetId { get; init; }
    public string Reason { get; init; } = string.Empty;
    public string Status { get; init; } = "pending";
    public string Subject { get; init; } = string.Empty;
    public string? TargetContent { get; init; }
    public int? PostId { get; init; }
    public int? AuthorId { get; init; }
    public string? AuthorName { get; init; }
    public string? AuthorAvatar { get; init; }
    public string? PostCaption { get; init; }
    public string? PostStatus { get; init; }
    public DateTime? PostCreatedAt { get; init; }
    public IReadOnlyList<string> PostImageUrls { get; init; } = [];
    public DateTime? CreatedAt { get; init; }
}

public sealed class PagedAdminReportsResponse
{
    public IReadOnlyList<AdminReportDto> Items { get; init; } = [];
    public int Page { get; init; }
    public int PageSize { get; init; }
    public int TotalCount { get; init; }
    public int TotalPages => PageSize > 0 ? (int)Math.Ceiling((double)TotalCount / PageSize) : 0;
}

public sealed class CreateReportRequest
{
    public string TargetType { get; init; } = "post";
    public int TargetId { get; init; }
    public string Reason { get; init; } = string.Empty;
}

public sealed class ResolveReportRequest
{
    public string Status { get; init; } = "resolved"; // resolved or dismissed
    public string? Action { get; init; } // none, hide_post, delete_post
    public string? Note { get; init; }
}

