using FashionAI.Core.DTOs.Admin;

namespace FashionAI.Core.Abstractions;

public interface IAdminPostService
{
    Task<PagedAdminPostsResponse> GetPageAsync(int adminId, string? status, int page, int pageSize, CancellationToken cancellationToken);
    Task<AdminPostResponse?> GetByIdAsync(int adminId, int postId, CancellationToken cancellationToken);
    Task<ModerationResultResponse?> HideAsync(int adminId, int postId, string reason, CancellationToken cancellationToken);
    Task<ModerationResultResponse?> RestoreAsync(int adminId, int postId, CancellationToken cancellationToken);
    Task<ModerationResultResponse?> DeleteAsync(int adminId, int postId, string reason, CancellationToken cancellationToken);
    Task<ModerationResultResponse?> ReviewAsync(int adminId, int postId, bool approve, string reason, CancellationToken cancellationToken);
}

public sealed class ModerationStateConflictException(string message) : Exception(message);
public sealed class ModerationValidationException(string message) : Exception(message);
