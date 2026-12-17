using FashionAI.Core.Entities;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Data;

internal static class AdminAccountQueries
{
    public static IQueryable<User> CurrentAccounts(this AppDbContext db) =>
        db.Users.AsNoTracking().Where(user => user.Status.ToLower() != "deleted");

    public static Task<int> CountCurrentAccountsWithRoleAsync(
        this AppDbContext db, string roleCode, CancellationToken cancellationToken)
    {
        var normalizedRole = roleCode.ToLowerInvariant();
        return db.UserRoles.AsNoTracking()
            .Where(link => link.Role.Code.ToLower() == normalizedRole && link.User.Status.ToLower() != "deleted")
            .Select(link => link.UserId)
            .Distinct()
            .CountAsync(cancellationToken);
    }

    public static IQueryable<Merchant> MerchantApplicationsAwaitingReview(this AppDbContext db) =>
        db.Merchants.AsNoTracking().Where(merchant =>
            merchant.Status.ToLower() == "pending" || merchant.Status.ToLower() == "needs_more_info");
}
