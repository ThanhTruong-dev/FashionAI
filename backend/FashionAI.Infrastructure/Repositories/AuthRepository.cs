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
         select new AuthUser(
             user.Id,
             user.PublicId,
             user.Email,
             user.PasswordHash,
             user.Status,
             profile == null || profile.DisplayName == "" ? user.Email : profile.DisplayName,
             profile == null ? null : profile.AvatarUrl,
             role == null || role.Code == "" ? "Shopper" : role.Code);

    public Task<AuthUser?> FindByEmailAsync(string email, CancellationToken cancellationToken) =>
        AuthUsers(dbContext.Users.AsNoTracking().Where(user => user.Email.ToLower() == email.ToLower()))
            .FirstOrDefaultAsync(cancellationToken);

    public Task<AuthUser?> FindByPublicIdAsync(Guid publicId, CancellationToken cancellationToken) =>
        AuthUsers(dbContext.Users.AsNoTracking().Where(user => user.PublicId == publicId))
            .FirstOrDefaultAsync(cancellationToken);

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
