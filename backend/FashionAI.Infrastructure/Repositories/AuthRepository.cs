using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;
using Microsoft.Data.SqlClient;

namespace FashionAI.Infrastructure.Repositories;

public sealed class AuthRepository(AppDbContext dbContext) : IAuthRepository
{
    private IQueryable<AuthUser> AuthUsers(IQueryable<User> users) =>
        from user in users
        join profile in dbContext.UserProfiles.AsNoTracking() on user.Id equals profile.UserId into profiles
        from profile in profiles.DefaultIfEmpty()
        join userRole in dbContext.UserRoles.AsNoTracking() on user.Id equals userRole.UserId into userRoles
        from userRole in userRoles.DefaultIfEmpty()
        join role in dbContext.Roles.AsNoTracking() on userRole.RoleId equals role.Id into roles
        from role in roles.DefaultIfEmpty()
        let effectiveRole = role == null || role.Code == "" || (role.Code == "Merchant" &&
            !dbContext.Merchants.Any(m => m.OwnerUserId == user.Id && (m.Status == "verified" || m.Status == "active")))
            ? "Shopper" : role.Code
        orderby role != null && (role.Code == "Admin" || role.Code == "SuperAdmin") ? 0 : role != null && role.Code == "Merchant" ? 1 : 2
        select new AuthUser(
            user.Id,
            user.PublicId,
            user.Email,
            user.PasswordHash,
            user.Status,
            profile == null || profile.DisplayName == "" ? user.Email : profile.DisplayName,
            profile == null ? null : profile.AvatarUrl,
            effectiveRole == "SuperAdmin" ? "Admin" : effectiveRole,
            dbContext.UserRoles.Any(ur => ur.UserId == user.Id && ur.Role.Code == "SuperAdmin"));

    public Task<AuthUser?> FindByEmailAsync(string email, CancellationToken cancellationToken) =>
        AuthUsers(dbContext.Users.AsNoTracking().Where(user => user.Email.ToLower() == email.ToLower()))
            .FirstOrDefaultAsync(cancellationToken);

    public Task<AuthUser?> FindByPublicIdAsync(Guid publicId, CancellationToken cancellationToken) =>
        AuthUsers(dbContext.Users.AsNoTracking().Where(user => user.PublicId == publicId))
            .FirstOrDefaultAsync(cancellationToken);

    public Task<AuthUser?> FindByGoogleSubjectAsync(string googleSubject, CancellationToken cancellationToken) =>
        AuthUsers(dbContext.Users.AsNoTracking().Where(user =>
            user.GoogleSubject == googleSubject ||
            dbContext.ExternalLogins.Any(login => login.UserId == user.Id && login.Provider == "Google" && login.Subject == googleSubject)))
            .FirstOrDefaultAsync(cancellationToken);

    public async Task<bool> LinkGoogleSubjectAsync(string email, string googleSubject, CancellationToken cancellationToken)
    {
        await using var transaction = await dbContext.Database.BeginTransactionAsync(cancellationToken);
        var user = await dbContext.Users.FirstOrDefaultAsync(item => item.Email.ToLower() == email.ToLower(), cancellationToken);
        if (user is null) return false;
        if (!string.IsNullOrEmpty(user.GoogleSubject) && user.GoogleSubject != googleSubject) return false;
        if (await dbContext.Users.AnyAsync(item => item.Id != user.Id && item.GoogleSubject == googleSubject, cancellationToken))
            return false;

        var existingLogins = await dbContext.ExternalLogins
            .Where(login => login.Provider == "Google" && (login.UserId == user.Id || login.Subject == googleSubject))
            .ToListAsync(cancellationToken);
        if (existingLogins.Any(login => login.UserId != user.Id || login.Subject != googleSubject))
            return false;

        if (existingLogins.Count == 0)
        {
            dbContext.ExternalLogins.Add(new ExternalLogin
            {
                UserId = user.Id,
                Provider = "Google",
                Subject = googleSubject
            });
        }

        user.GoogleSubject = googleSubject;
        user.IsEmailVerified = true;
        try
        {
            await dbContext.SaveChangesAsync(cancellationToken);
            await transaction.CommitAsync(cancellationToken);
            return true;
        }
        catch (DbUpdateException exception) when (exception.InnerException is SqlException sqlException && sqlException.Number is 2601 or 2627)
        {
            await transaction.RollbackAsync(cancellationToken);
            dbContext.ChangeTracker.Clear();
            return false;
        }
    }

    public Task<bool> EmailExistsAsync(string email, CancellationToken cancellationToken) =>
        dbContext.Users.AsNoTracking().AnyAsync(user => user.Email.ToLower() == email.ToLower(), cancellationToken);

    public Task<bool> UsernameExistsAsync(string username, CancellationToken cancellationToken) =>
        dbContext.Users.AsNoTracking().AnyAsync(user => user.Username.ToLower() == username.ToLower(), cancellationToken);

    public Task<Role?> FindRoleByCodeAsync(string roleCode, CancellationToken cancellationToken) =>
        dbContext.Roles.AsNoTracking().FirstOrDefaultAsync(role => role.Code == roleCode, cancellationToken);

    public async Task<bool> CreateAccountAsync(User user, UserProfile profile, int roleId, bool createMerchantProfile, CancellationToken cancellationToken)
    {
        await using var transaction = await dbContext.Database.BeginTransactionAsync(cancellationToken);
        try
        {
            dbContext.Users.Add(user);
            await dbContext.SaveChangesAsync(cancellationToken);

            profile.UserId = user.Id;
            dbContext.UserProfiles.Add(profile);
            dbContext.UserRoles.Add(new UserRole { UserId = user.Id, RoleId = roleId });
            if (!string.IsNullOrWhiteSpace(user.GoogleSubject))
            {
                dbContext.ExternalLogins.Add(new ExternalLogin
                {
                    UserId = user.Id,
                    Provider = "Google",
                    Subject = user.GoogleSubject
                });
            }
            if (createMerchantProfile)
            {
                dbContext.Merchants.Add(new Merchant
                {
                    OwnerUserId = user.Id,
                    ShopName = string.Empty,
                    Status = "pending"
                });
            }

            await dbContext.SaveChangesAsync(cancellationToken);
            await transaction.CommitAsync(cancellationToken);
            return true;
        }
        catch (DbUpdateException exception) when (exception.InnerException is SqlException sqlException && sqlException.Number is 2601 or 2627)
        {
            await transaction.RollbackAsync(cancellationToken);
            return false;
        }
    }
}
