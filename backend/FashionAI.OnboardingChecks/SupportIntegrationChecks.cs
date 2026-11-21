using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Auth;
using FashionAI.Core.DTOs.Merchant;
using FashionAI.Core.Entities;
using FashionAI.Infrastructure.Data;
using FashionAI.Infrastructure.Repositories;
using FashionAI.Infrastructure.Services;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;

internal static class SupportIntegrationChecks
{
    public static async Task RunAsync(IConfiguration config, LoginSessionContext session)
    {
        var connection = Environment.GetEnvironmentVariable("ConnectionStrings__DefaultConnection") ?? throw new Exception("Set a local test connection explicitly.");
        var builder = new SqlConnectionStringBuilder(connection);
        if (Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT") != "Development" || builder.InitialCatalog != "fashionai_db" ||
            !new[] { "localhost,1433", "127.0.0.1,1433" }.Contains(builder.DataSource)) throw new Exception("Integration checks allow only the explicitly configured local fashionai_db.");
        await using var db = new AppDbContext(new DbContextOptionsBuilder<AppDbContext>().UseSqlServer(connection).Options);
        var users = new List<User>();
        var count = 0;
        void Check(bool success, string message) { if (!success) throw new Exception(message); count++; }
        async Task Denied(Func<Task> action, int status)
        {
            try { await action(); throw new Exception($"Expected rejection {status}."); }
            catch (MerchantSupportException error) { Check(error.StatusCode == status, $"Expected {status}, got {error.StatusCode}."); }
        }
        try
        {
            var roles = await db.Roles.ToDictionaryAsync(x => x.Code, x => x.Id);
            foreach (var label in new[] { "merchantA", "merchantB", "adminA", "adminB", "shopper" })
            {
                var tag = Guid.NewGuid().ToString("N");
                var user = new User { Email = $"support-check-{tag}@example.invalid", Username = "check_" + tag, PasswordHash = BCrypt.Net.BCrypt.HashPassword(Guid.NewGuid().ToString()), Status = "active" };
                db.Users.Add(user); await db.SaveChangesAsync(); users.Add(user);
                db.UserProfiles.Add(new UserProfile { UserId = user.Id, DisplayName = label });
                db.UserRoles.Add(new UserRole { UserId = user.Id, RoleId = roles[label.StartsWith("admin") ? "Admin" : "Shopper"] });
            }
            await db.SaveChangesAsync();
            var authRepo = new AuthRepository(db);
            var auth = new AuthService(authRepo, new AccountManagementRepository(db), config);
            var googleSub = "google-sub-" + Guid.NewGuid().ToString("N");
            var onboarding = new IdentityOnboardingService(db, new StubGoogleVerifier(googleSub, users[4].Email), auth);
            await onboarding.LinkGoogleAsync(users[4].PublicId, new GoogleSignInRequest { Credential = "stub-credential" }, default);
            Check((await db.Users.AsNoTracking().SingleAsync(x => x.Id == users[4].Id)).GoogleSubject == googleSub, "LinkGoogleAsync must synchronize Users.GoogleSubject.");
            Check(await db.ExternalLogins.AsNoTracking().AnyAsync(x => x.UserId == users[4].Id && x.Provider == "Google" && x.Subject == googleSub), "LinkGoogleAsync must persist ExternalLogins.");
            Check((await authRepo.FindByGoogleSubjectAsync(googleSub, default))?.PublicId == users[4].PublicId, "AuthRepository must resolve linked Google subject.");
            Check((await onboarding.GoogleSignInAsync(new GoogleSignInRequest { Credential = "stub-credential" }, session, default)).Data?.UserId == users[4].PublicId, "Onboarding Google sign-in must resolve linked account.");
            var contract = onboarding.GetContract();
            var request = new MerchantEnrollmentRequest { ShopName = "Integration shop", LegalName = "Integration representative", ContactPhone = "0901234567", AcceptContract = true, ContractVersion = contract.Version };
            var enrolled = await onboarding.EnrollMerchantAsync(users[0].PublicId, request, session, default);
            Check(enrolled.Data?.Role == "Merchant", "Enrollment must return a merchant session.");
            Check(await db.UserRoles.CountAsync(x => x.UserId == users[0].Id && (x.Role.Code == "Merchant" || x.Role.Code == "Shopper")) == 2, "Shopper and Merchant roles must both be retained.");
            await onboarding.EnrollMerchantAsync(users[0].PublicId, request, session, default);
            Check(await db.MerchantAgreements.CountAsync(x => x.UserId == users[0].Id) == 1, "Enrollment must be idempotent.");
            Check((await onboarding.GetMerchantStatusAsync(users[0].PublicId, default)).ContractVersion == contract.Version, "Accepted contract must be available after reload.");
            await onboarding.EnrollMerchantAsync(users[1].PublicId, request, session, default);
            var service = new MerchantSupportService(db);
            var adminABefore = (await service.NotificationsAsync(users[2].PublicId, true, default)).UnreadCount;
            var adminBBefore = (await service.NotificationsAsync(users[3].PublicId, true, default)).UnreadCount;
            var ticket = await service.CreateAsync(users[0].PublicId, new CreateMerchantSupportRequest { Subject = "Integration sales issue", Category = "products", Content = "A product needs support." }, default);
            Check((await service.ListAsync(users[0].PublicId, false, 1, default)).Items.Any(x => x.Id == ticket), "Merchant must see their ticket.");
            Check(!(await service.ListAsync(users[1].PublicId, false, 1, default)).Items.Any(x => x.Id == ticket), "Merchant must not see another merchant's ticket.");
            await Denied(async () => await service.GetAsync(users[1].PublicId, false, ticket, null, default), 404);
            await Denied(() => service.ReplyAsync(users[1].PublicId, false, ticket, new() { Content = "Forbidden" }, default), 404);
            await Denied(async () => await service.CreateAsync(users[4].PublicId, new() { Subject = "Forbidden request", Content = "Forbidden request" }, default), 403);
            Check((await service.NotificationsAsync(users[2].PublicId, true, default)).UnreadCount == adminABefore + 1, "New ticket must notify Admin.");
            var conversation = await service.GetAsync(users[2].PublicId, true, ticket, null, default);
            await service.MarkReadAsync(users[2].PublicId, true, ticket, conversation.Messages.Last().Id, default);
            Check((await service.NotificationsAsync(users[2].PublicId, true, default)).UnreadCount == adminABefore, "Opening a ticket marks it read for that Admin.");
            Check((await service.NotificationsAsync(users[3].PublicId, true, default)).UnreadCount == adminBBefore + 1, "Read status must be independent for each Admin.");
            await service.ReplyAsync(users[2].PublicId, true, ticket, new() { Content = "Admin reply" }, default);
            Check((await service.NotificationsAsync(users[0].PublicId, false, default)).UnreadCount == 1, "Admin reply must notify the owner.");
            Check((await service.NotificationsAsync(users[1].PublicId, false, default)).UnreadCount == 0, "Other merchants must not receive this notification.");
            conversation = await service.GetAsync(users[0].PublicId, false, ticket, null, default);
            Check(conversation.Messages.Last().SenderRole == "Admin" && conversation.Status == "answered", "Reply must be persisted with the Admin sender.");
            await service.MarkReadAsync(users[0].PublicId, false, ticket, conversation.Messages.Last().Id, default);
            Check((await service.NotificationsAsync(users[0].PublicId, false, default)).UnreadCount == 0, "Merchant can mark the reply read.");
            await service.SetStatusAsync(users[2].PublicId, ticket, "closed", default);
            await Denied(() => service.ReplyAsync(users[0].PublicId, false, ticket, new() { Content = "Closed reply" }, default), 409);
            await service.SetStatusAsync(users[2].PublicId, ticket, "open", default);
            await service.ReplyAsync(users[0].PublicId, false, ticket, new() { Content = "Follow-up from merchant" }, default);
            Check((await service.GetAsync(users[2].PublicId, true, ticket, null, default)).Messages.Count == 3, "Reopened conversation preserves all messages.");
            Console.WriteLine($"PASS: {count} SQL integration checks for contract enrollment, roles, replies, notifications and access isolation.");
        }
        finally
        {
            // Remove only fixtures created by this invocation; preserve all real accounts and tickets.
            db.ChangeTracker.Clear();
            var ids = users.Select(x => x.Id).ToArray();
            var tickets = await db.MerchantSupportTickets.Where(x => ids.Contains(x.Merchant.OwnerUserId)).Select(x => x.Id).ToArrayAsync();
            await db.MerchantSupportReads.Where(x => tickets.Contains(x.TicketId)).ExecuteDeleteAsync();
            await db.MerchantSupportMessages.Where(x => tickets.Contains(x.TicketId)).ExecuteDeleteAsync();
            await db.MerchantSupportTickets.Where(x => tickets.Contains(x.Id)).ExecuteDeleteAsync();
            await db.ExternalLogins.Where(x => ids.Contains(x.UserId)).ExecuteDeleteAsync();
            await db.MerchantAgreements.Where(x => ids.Contains(x.UserId)).ExecuteDeleteAsync();
            await db.UserSessions.Where(x => ids.Contains(x.UserId)).ExecuteDeleteAsync();
            await db.UserRoles.Where(x => ids.Contains(x.UserId)).ExecuteDeleteAsync();
            await db.Merchants.Where(x => ids.Contains(x.OwnerUserId)).ExecuteDeleteAsync();
            await db.UserProfiles.Where(x => ids.Contains(x.UserId)).ExecuteDeleteAsync();
            await db.Users.Where(x => ids.Contains(x.Id)).ExecuteDeleteAsync();
            Console.WriteLine("Integration fixtures removed; existing data retained.");
        }
    }

    private sealed class StubGoogleVerifier(string subject, string email) : FashionAI.Core.Interfaces.IGoogleIdentityVerifier
    {
        public Task<GoogleIdentity> VerifyAsync(string credential, CancellationToken cancellationToken) =>
            Task.FromResult(new GoogleIdentity(subject, email, "Stub Google User", null));
    }
}
