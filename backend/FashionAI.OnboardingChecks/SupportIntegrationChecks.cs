using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Admin;
using FashionAI.Core.Catalog;
using FashionAI.Infrastructure.Catalog;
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
        var localServer = new[] { @"lpc:.\SQLEXPRESS", @".\SQLEXPRESS", "localhost,1433", "127.0.0.1,1433" };
        if (Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT") != "Development" ||
            !builder.InitialCatalog.StartsWith("fashionai_test_", StringComparison.OrdinalIgnoreCase) ||
            !localServer.Contains(builder.DataSource, StringComparer.OrdinalIgnoreCase))
            throw new Exception("Integration checks require a dedicated local fashionai_test_* database.");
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
            var httpEndpoint = Environment.GetEnvironmentVariable("MERCHANT_TEST_API");
            var labels = new List<string> { "merchantA", "merchantB", "adminA", "adminB", "shopper" };
            if (httpEndpoint != null) labels.AddRange(["httpA", "httpB", "httpRejected"]);
            foreach (var label in labels)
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
            Check(enrolled.Data?.Role == "Shopper", "Pending enrollment must return a Shopper session.");
            Check(!await db.UserRoles.AnyAsync(x => x.UserId == users[0].Id && x.Role.Code == "Merchant"), "No Merchant role before approval.");
            await onboarding.EnrollMerchantAsync(users[0].PublicId, request, session, default);
            Check(await db.MerchantAgreements.CountAsync(x => x.UserId == users[0].Id) == 1, "Enrollment must be idempotent.");
            Check((await onboarding.GetMerchantStatusAsync(users[0].PublicId, default)).ContractVersion == contract.Version, "Accepted contract must be available after reload.");
            await onboarding.EnrollMerchantAsync(users[1].PublicId, request, session, default);
            var reviewer = new AdminAccountManagementRepository(db);
            var shopA = await db.Merchants.SingleAsync(m => m.OwnerUserId == users[0].Id);
            var shopB = await db.Merchants.SingleAsync(m => m.OwnerUserId == users[1].Id);
            var settings = new CatalogExperienceService(db, null!);
            async Task SettingsDenied(Func<Task> action, int expected)
            {
                try { await action(); throw new Exception("Expected catalog rejection."); }
                catch (CatalogException e) { Check(e.StatusCode == expected, $"Expected {expected}, got {e.StatusCode}."); }
            }
            await SettingsDenied(() => settings.SaveSettingsAsync(users[0].Id, new() { StoreName = "Pending" }, default), 403);
            Check((await reviewer.ReviewMerchantVerificationAsync(users[2].Id, shopA.Id,
                new() { Decision = "request_changes", Note = "Cần thông tin bổ sung" }, default)).IsSuccess, "Admin can request more information.");
            Check((await onboarding.GetMerchantStatusAsync(users[0].PublicId, default)).ReviewNote == "Cần thông tin bổ sung", "Applicant can read the review note.");
            foreach (var shop in new[] { shopA, shopB })
                Check((await reviewer.ReviewMerchantVerificationAsync(users[2].Id, shop.Id, new() { Decision = "approve" }, default)).IsSuccess, "Approval succeeds.");
            Check((await auth.CreateSessionAsync(users[0].PublicId, session, default)).Data?.Role == "Merchant", "Approved owner receives Merchant access.");
            Check(await db.UserRoles.CountAsync(x => x.UserId == users[0].Id && (x.Role.Code == "Merchant" || x.Role.Code == "Shopper")) == 2, "Approval retains Shopper.");
            var original = await settings.SettingsAsync(null, default);
            var saved = await settings.SaveSettingsAsync(users[0].Id, new() { StoreName = "Studio A", RecommendationLimit = 2, LowStockThreshold = 15 }, default);
            await settings.SaveSettingsAsync(users[1].Id, new() { StoreName = "Studio B", RecommendationLimit = 9, LowStockThreshold = 3 }, default);
            Check((await settings.SettingsAsync(users[0].Id, default)) == saved && saved.Revision == 1, "Store A settings survive Store B writes.");
            Check((await settings.SettingsAsync(users[1].Id, default)).RecommendationLimit == 9, "Store B has its own settings.");
            Check((await settings.SettingsAsync(null, default)) == original, "Public defaults are preserved.");
            await SettingsDenied(() => settings.SaveSettingsAsync(users[0].Id, new() { StoreName = "Stale", Revision = 0 }, default), 409);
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
            Check(conversation.Messages.Last().SenderRole == "Admin" && conversation.Status == "in_progress", "Reply must be persisted with the Admin sender.");
            await service.MarkReadAsync(users[0].PublicId, false, ticket, conversation.Messages.Last().Id, default);
            Check((await service.NotificationsAsync(users[0].PublicId, false, default)).UnreadCount == 0, "Merchant can mark the reply read.");
            await service.SetStatusAsync(users[2].PublicId, ticket, "closed", default);
            await Denied(() => service.ReplyAsync(users[0].PublicId, false, ticket, new() { Content = "Closed reply" }, default), 409);
            await service.SetStatusAsync(users[2].PublicId, ticket, "open", default);
            await service.ReplyAsync(users[0].PublicId, false, ticket, new() { Content = "Follow-up from merchant" }, default);
            Check((await service.GetAsync(users[2].PublicId, true, ticket, null, default)).Messages.Select(m => m.Content).SequenceEqual(new[] { "A product needs support.", "Admin reply", "[Cập nhật trạng thái] Quản trị viên đã chuyển phản hồi của bạn sang trạng thái: Đã xử lý (Đóng trao đổi).", "Follow-up from merchant" }), "Reopened conversation preserves replies and the status notification.");
            await onboarding.EnrollMerchantAsync(users[4].PublicId, request, session, default);
            var rejected = await db.Merchants.SingleAsync(x => x.OwnerUserId == users[4].Id);
            Check(!(await reviewer.ReviewMerchantVerificationAsync(users[2].Id, rejected.Id, new() { Decision = "reject" }, default)).IsSuccess, "Reject requires a reason.");
            Check((await reviewer.ReviewMerchantVerificationAsync(users[2].Id, rejected.Id, new() { Decision = "reject", Note = "Thiếu giấy xác minh" }, default)).IsSuccess, "Reject with reason succeeds.");
            var status = await onboarding.GetMerchantStatusAsync(users[4].PublicId, default);
            Check(!status.IsMerchant && status.MerchantStatus == "rejected" && status.ReviewNote == "Thiếu giấy xác minh", "Applicant can see rejection and reason.");
            Check((await auth.CreateSessionAsync(users[4].PublicId, session, default)).Data?.Role == "Shopper", "Rejected applicant keeps Shopper role.");
            Check((await reviewer.ReviewMerchantVerificationAsync(users[2].Id, rejected.Id, new() { Decision = "approve" }, default)).ErrorType == AdminManagementError.Conflict, "Final decision is protected against a second review.");
            if (httpEndpoint != null)
                await MerchantHttpChecks.RunAsync(httpEndpoint, builder.InitialCatalog, db, auth, session, users, request);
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
            await db.CatalogStoreSettings.Where(x => db.Merchants.Any(m => m.Id == x.MerchantId && ids.Contains(m.OwnerUserId))).ExecuteDeleteAsync();
            await db.AdminModerationActions.Where(x => ids.Contains(x.AdminUserId)).ExecuteDeleteAsync();
            await db.ExternalLogins.Where(x => ids.Contains(x.UserId)).ExecuteDeleteAsync();
            await db.MerchantAgreements.Where(x => ids.Contains(x.UserId)).ExecuteDeleteAsync();
            await db.UserSessions.Where(x => ids.Contains(x.UserId)).ExecuteDeleteAsync();
            await db.AiCreditTransactions.Where(x => ids.Contains(x.UserId)).ExecuteDeleteAsync();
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
