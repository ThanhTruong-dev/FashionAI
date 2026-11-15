using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;
using Microsoft.Data.SqlClient;

namespace FashionAI.Infrastructure.Repositories;

public sealed class AuthRepository(AppDbContext dbContext) : IAuthRepository
{
    public Task<AuthUser?> FindByFacebookSubjectAsync(string facebookSubject, CancellationToken cancellationToken) =>
        (from user in dbContext.Users.AsNoTracking()
         where user.FacebookSubject == facebookSubject
         join profile in dbContext.UserProfiles.AsNoTracking() on user.Id equals profile.UserId into profiles
         from profile in profiles.DefaultIfEmpty()
         join userRole in dbContext.UserRoles.AsNoTracking() on user.Id equals userRole.UserId into userRoles
         from userRole in userRoles.DefaultIfEmpty()
         join role in dbContext.Roles.AsNoTracking() on userRole.RoleId equals role.Id into roles
         from role in roles.DefaultIfEmpty()
         select new AuthUser(
             user.Id,
             user.PublicId,
             user.Email,
             user.PasswordHash,
             user.Status,
             profile == null || profile.DisplayName == "" ? user.Email : profile.DisplayName,
             profile == null ? null : profile.AvatarUrl,
             role == null || role.Code == "" ? "Shopper" : role.Code))
        .FirstOrDefaultAsync(cancellationToken);

    public Task<AuthUser?> FindByGoogleSubjectAsync(string googleSubject, CancellationToken cancellationToken) =>
        (from user in dbContext.Users.AsNoTracking()
         where user.GoogleSubject == googleSubject
         join profile in dbContext.UserProfiles.AsNoTracking() on user.Id equals profile.UserId into profiles
         from profile in profiles.DefaultIfEmpty()
         join userRole in dbContext.UserRoles.AsNoTracking() on user.Id equals userRole.UserId into userRoles
         from userRole in userRoles.DefaultIfEmpty()
         join role in dbContext.Roles.AsNoTracking() on userRole.RoleId equals role.Id into roles
         from role in roles.DefaultIfEmpty()
         select new AuthUser(
             user.Id,
             user.PublicId,
             user.Email,
             user.PasswordHash,
             user.Status,
             profile == null || profile.DisplayName == "" ? user.Email : profile.DisplayName,
             profile == null ? null : profile.AvatarUrl,
             role == null || role.Code == "" ? "Shopper" : role.Code))
        .FirstOrDefaultAsync(cancellationToken);

    public async Task<bool> LinkGoogleSubjectAsync(string email, string googleSubject, CancellationToken cancellationToken)
    {
        var user = await dbContext.Users.FirstOrDefaultAsync(item => item.Email.ToLower() == email.ToLower(), cancellationToken);
        if (user is null) return false;
        if (!string.IsNullOrEmpty(user.GoogleSubject)) return user.GoogleSubject == googleSubject;
        user.GoogleSubject = googleSubject;
        user.IsEmailVerified = true;
        try
        {
            await dbContext.SaveChangesAsync(cancellationToken);
            return true;
        }
        catch (DbUpdateException exception) when (exception.InnerException is SqlException sqlException && sqlException.Number is 2601 or 2627)
        {
            dbContext.Entry(user).State = EntityState.Detached;
            return false;
        }
    }

    public Task<AuthUser?> FindByEmailAsync(string email, CancellationToken cancellationToken) =>
        (from user in dbContext.Users.AsNoTracking()
         where user.Email.ToLower() == email.ToLower()
         join profile in dbContext.UserProfiles.AsNoTracking() on user.Id equals profile.UserId into profiles
         from profile in profiles.DefaultIfEmpty()
         join userRole in dbContext.UserRoles.AsNoTracking() on user.Id equals userRole.UserId into userRoles
         from userRole in userRoles.DefaultIfEmpty()
         join role in dbContext.Roles.AsNoTracking() on userRole.RoleId equals role.Id into roles
         from role in roles.DefaultIfEmpty()
         orderby role != null && role.Code == "Admin" ? 0 : role != null && role.Code == "Merchant" ? 1 : 2
         select new AuthUser(
             user.Id,
             user.PublicId,
             user.Email,
             user.PasswordHash,
             user.Status,
             profile == null || profile.DisplayName == "" ? user.Email : profile.DisplayName,
             profile == null ? null : profile.AvatarUrl,
             role == null || role.Code == "" ? "Shopper" : role.Code))
        .FirstOrDefaultAsync(cancellationToken);

    public async Task<AuthUser?> FindByPublicIdAsync(Guid userId, CancellationToken cancellationToken)
    {
        var email = await dbContext.Users.AsNoTracking().Where(user => user.PublicId == userId)
            .Select(user => user.Email).SingleOrDefaultAsync(cancellationToken);
        return email is null ? null : await FindByEmailAsync(email, cancellationToken);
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
