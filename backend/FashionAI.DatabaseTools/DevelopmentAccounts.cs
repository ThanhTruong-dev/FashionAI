using FashionAI.Core.Entities;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.DatabaseTools;

internal static class DevelopmentAccounts
{
    // Matches the explicitly requested frontend demo account. Invoked only by the local Development database tool.
    public static async Task CreateDemoAdminAsync(AppDbContext db)
    {
        const string email = "admin@fashionai.example";
        await using var transaction = await db.Database.BeginTransactionAsync(System.Data.IsolationLevel.Serializable);
        var role = await db.Roles.SingleAsync(x => x.Code == "Admin");
        var user = await db.Users.SingleOrDefaultAsync(x => x.Email == email);
        if (user is null)
        {
            var username = await db.Users.AnyAsync(x => x.Username == "fashionai-admin")
                ? "admin_" + Guid.NewGuid().ToString("N") : "fashionai-admin";
            user = new User { Email = email, Username = username, PasswordHash = BCrypt.Net.BCrypt.HashPassword("Admin@1234"), Status = "active" };
            db.Users.Add(user);
            await db.SaveChangesAsync();
            db.UserProfiles.Add(new UserProfile { UserId = user.Id, DisplayName = "Quản trị viên", IsProfilePublic = false });
            Console.WriteLine("Created local demo Admin account: admin@fashionai.example");
        }
        else Console.WriteLine("Existing account retained; its password was not changed: admin@fashionai.example");
        if (!await db.UserRoles.AnyAsync(x => x.UserId == user.Id && x.RoleId == role.Id))
            db.UserRoles.Add(new UserRole { UserId = user.Id, RoleId = role.Id });
        await db.SaveChangesAsync();
        await transaction.CommitAsync();
        Console.WriteLine("PASS: local demo Admin role is assigned.");
    }
}
