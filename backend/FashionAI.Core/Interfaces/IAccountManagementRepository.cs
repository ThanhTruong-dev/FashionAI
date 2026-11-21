using FashionAI.Core.Entities;

namespace FashionAI.Core.Interfaces;

public interface IAccountManagementRepository
{
    Task<User?> FindUserByPublicIdAsync(Guid publicId, CancellationToken cancellationToken);
    Task<UserProfile?> FindProfileByUserIdAsync(int userId, CancellationToken cancellationToken);
    Task AddProfileAsync(UserProfile profile, CancellationToken cancellationToken);
    Task<bool> EmailExistsAsync(string email, int exceptUserId, CancellationToken cancellationToken);
    Task<bool> UsernameExistsAsync(string username, int exceptUserId, CancellationToken cancellationToken);
    Task<IReadOnlyList<UserSession>> GetActiveSessionsAsync(int userId, CancellationToken cancellationToken);
    Task<UserSession?> GetSessionAsync(int userId, Guid sessionId, CancellationToken cancellationToken);
    Task CreateSessionAsync(UserSession session, CancellationToken cancellationToken);
    Task<bool> RotateSessionAsync(Guid previousSessionId, UserSession replacement, DateTime rotatedAt, CancellationToken cancellationToken);
    Task<bool> RevokeSessionAsync(int userId, Guid sessionId, DateTime revokedAt, CancellationToken cancellationToken);
    Task<bool> IsSessionActiveAsync(Guid publicUserId, Guid sessionId, CancellationToken cancellationToken);
    Task<int> RevokeOtherSessionsAsync(int userId, Guid currentSessionId, DateTime revokedAt, CancellationToken cancellationToken);
    Task AddDataExportRequestAsync(DataExportRequest request, CancellationToken cancellationToken);
    Task AddDeletionRequestAsync(AccountDeletionRequest request, CancellationToken cancellationToken);
    Task SaveChangesAsync(CancellationToken cancellationToken);
}
