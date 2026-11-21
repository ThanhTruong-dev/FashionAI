using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Repositories;

public sealed class AccountManagementRepository(AppDbContext dbContext) : IAccountManagementRepository
{
    public Task<User?> FindUserByPublicIdAsync(Guid publicId, CancellationToken cancellationToken) =>
        dbContext.Users.FirstOrDefaultAsync(user => user.PublicId == publicId, cancellationToken);

    public Task<UserProfile?> FindProfileByUserIdAsync(int userId, CancellationToken cancellationToken) =>
        dbContext.UserProfiles.FirstOrDefaultAsync(profile => profile.UserId == userId, cancellationToken);

    public async Task AddProfileAsync(UserProfile profile, CancellationToken cancellationToken)
    {
        dbContext.UserProfiles.Add(profile);
        await dbContext.SaveChangesAsync(cancellationToken);
    }

    public Task<bool> EmailExistsAsync(string email, int exceptUserId, CancellationToken cancellationToken) =>
        dbContext.Users.AsNoTracking().AnyAsync(user => user.Id != exceptUserId && user.Email.ToLower() == email.ToLower(), cancellationToken);

    public Task<bool> UsernameExistsAsync(string username, int exceptUserId, CancellationToken cancellationToken) =>
        dbContext.Users.AsNoTracking().AnyAsync(user => user.Id != exceptUserId && user.Username.ToLower() == username.ToLower(), cancellationToken);

    public async Task<IReadOnlyList<UserSession>> GetActiveSessionsAsync(int userId, CancellationToken cancellationToken) =>
        await dbContext.UserSessions.AsNoTracking()
            .Where(session => session.UserId == userId && session.RevokedAt == null && session.ExpiresAt > DateTime.UtcNow)
            .OrderByDescending(session => session.LastActiveAt)
            .ToListAsync(cancellationToken);

    public Task<UserSession?> GetSessionAsync(int userId, Guid sessionId, CancellationToken cancellationToken) =>
        dbContext.UserSessions.AsNoTracking()
            .FirstOrDefaultAsync(session => session.UserId == userId && session.SessionId == sessionId && session.RevokedAt == null, cancellationToken);

    public async Task CreateSessionAsync(UserSession session, CancellationToken cancellationToken)
    {
        dbContext.UserSessions.Add(session);
        await dbContext.SaveChangesAsync(cancellationToken);
    }

    public async Task<bool> RotateSessionAsync(Guid previousSessionId, UserSession replacement, DateTime rotatedAt, CancellationToken cancellationToken)
    {
        await using var transaction = await dbContext.Database.BeginTransactionAsync(cancellationToken);
        // The conditional update claims the old session exactly once, including concurrent refresh requests.
        var revoked = await dbContext.UserSessions
            .Where(session => session.SessionId == previousSessionId
                && session.UserId == replacement.UserId
                && session.RevokedAt == null
                && session.ExpiresAt > rotatedAt
                && session.ExpiresAt == replacement.ExpiresAt
                && session.User.Status == "active")
            .ExecuteUpdateAsync(setters => setters.SetProperty(session => session.RevokedAt, rotatedAt), cancellationToken);
        if (revoked != 1)
        {
            await transaction.RollbackAsync(cancellationToken);
            return false;
        }

        dbContext.UserSessions.Add(replacement);
        await dbContext.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return true;
    }

    public async Task<bool> RevokeSessionAsync(int userId, Guid sessionId, DateTime revokedAt, CancellationToken cancellationToken)
    {
        var updated = await dbContext.UserSessions
            .Where(session => session.UserId == userId && session.SessionId == sessionId &&
                session.RevokedAt == null && session.ExpiresAt > revokedAt && session.User.Status == "active")
            .ExecuteUpdateAsync(setters => setters.SetProperty(session => session.RevokedAt, revokedAt), cancellationToken);
        return updated == 1;
    }

    public async Task<bool> IsSessionActiveAsync(Guid publicUserId, Guid sessionId, CancellationToken cancellationToken)
    {
        var session = await dbContext.UserSessions
            .Include(item => item.User)
            .FirstOrDefaultAsync(item => item.SessionId == sessionId && item.User.PublicId == publicUserId, cancellationToken);
        if (session is null || session.RevokedAt.HasValue || session.ExpiresAt <= DateTime.UtcNow || session.User.Status != "active")
        {
            return false;
        }

        var now = DateTime.UtcNow;
        if (session.LastActiveAt <= now.AddMinutes(-5))
        {
            session.LastActiveAt = now;
            await dbContext.SaveChangesAsync(cancellationToken);
        }

        return true;
    }

    public Task<int> RevokeOtherSessionsAsync(int userId, Guid currentSessionId, DateTime revokedAt, CancellationToken cancellationToken) =>
        dbContext.UserSessions
            .Where(session => session.UserId == userId && session.SessionId != currentSessionId && session.RevokedAt == null)
            .ExecuteUpdateAsync(setters => setters.SetProperty(session => session.RevokedAt, revokedAt), cancellationToken);

    public async Task AddDataExportRequestAsync(DataExportRequest request, CancellationToken cancellationToken)
    {
        dbContext.DataExportRequests.Add(request);
        await dbContext.SaveChangesAsync(cancellationToken);
    }

    public async Task AddDeletionRequestAsync(AccountDeletionRequest request, CancellationToken cancellationToken)
    {
        dbContext.AccountDeletionRequests.Add(request);
        await dbContext.SaveChangesAsync(cancellationToken);
    }

    public Task SaveChangesAsync(CancellationToken cancellationToken) => dbContext.SaveChangesAsync(cancellationToken);
}
