using System.Net;
using System.Security.Claims;
using FashionAI.API.Controllers.User;
using FashionAI.Core.Common;
using FashionAI.Core.Contracts.Catalog;
using FashionAI.Core.Contracts.History;
using FashionAI.Core.Contracts.Recommendation;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using FashionAI.Infrastructure.Repositories;
using FashionAI.Infrastructure.Services;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.FileProviders;
using Microsoft.Extensions.Logging.Abstractions;

namespace FashionAI.QuotaRegression;

// Real SQL Server locking and the real controller. The AI dependency is held on a
// barrier so overlap is deterministic; no sleeps, migrations or shared database writes.
internal static class AuditRegressionChecks
{
    private static string _connection = "";
    private static readonly TestEnvironment EnvironmentStub = new();
    private static readonly string Suffix = Guid.NewGuid().ToString("N")[..12];

    public static async Task RunAsync()
    {
        await QuotaReadFailureMappingsAsync();
        var cs = new SqlConnectionStringBuilder(Environment.GetEnvironmentVariable("ConnectionStrings__DefaultConnection"));
        var localServer = cs.DataSource.Equals("127.0.0.1,1433", StringComparison.OrdinalIgnoreCase) ||
                          cs.DataSource.Equals(@"localhost\SQLEXPRESS", StringComparison.OrdinalIgnoreCase) ||
                          cs.DataSource.Equals(@"(localdb)\MSSQLLocalDB", StringComparison.OrdinalIgnoreCase);
        var isolatedTest = System.Text.RegularExpressions.Regex.IsMatch(cs.InitialCatalog, "^fashionai_fix_test_[a-zA-Z0-9_]+$");
        var explicitRehearsal = Environment.GetEnvironmentVariable("FASHIONAI_MIGRATION_REHEARSAL") == "1" &&
                                cs.InitialCatalog == "fashionai_migration_rehearsal_20261117";
        if (Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT") != "Development" ||
            !(isolatedTest || explicitRehearsal) || !localServer)
            throw new InvalidOperationException("Audit checks require a local fashionai_fix_test_* database on Docker SQL Server or SQL Express/LocalDB and Development environment.");
        _connection = cs.ConnectionString;
        var masterConnection = new SqlConnectionStringBuilder(_connection) { InitialCatalog = "master" };
        await using (var master = new SqlConnection(masterConnection.ConnectionString))
        {
            await master.OpenAsync();
            await using var check = master.CreateCommand();
            check.CommandText = "SELECT DB_ID(@name)";
            check.Parameters.AddWithValue("@name", cs.InitialCatalog);
            if (await check.ExecuteScalarAsync() is DBNull)
            {
                // Create only this new isolated database from the current EF model. Never run migrations here.
                await using var fresh = Context();
                await fresh.Database.EnsureCreatedAsync();
                Console.WriteLine("PASS: created isolated test database from the current model (no migrations)");
            }
        }
        await using (var db = Context())
        {
            await db.Database.OpenConnectionAsync();
            var tables = await db.Database.SqlQueryRaw<int>("SELECT COUNT(*) AS [Value] FROM sys.tables WHERE name IN ('ai_credit_transactions', 'user_sessions', 'ai_recommendation_runs')").SingleAsync();
            Require(tables == 3, "isolated database has the current quota, auth and history tables");
        }
        await OneCreditOverlapAsync();
        await FailedAndCancelledAiAsync();
        await WelcomeOverlapAsync();
        await FinalizationAndFailureBoundariesAsync();
        await DataReferencesAsync();
        await RefreshRotationSqlAsync();
        await SessionLogoutSqlAsync();
        Console.WriteLine("PASS: all audit regression checks completed; isolated fixtures retained.");
    }

    private static async Task QuotaReadFailureMappingsAsync()
    {
        var config = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?> { ["Payments:EnableDemo"] = "true" })
            .Build();
        var controller = new VipController(new TimeoutVip(), EnvironmentStub, config, NullLogger<VipController>.Instance)
        {
            ControllerContext = new ControllerContext
            {
                HttpContext = new DefaultHttpContext
                {
                    User = new ClaimsPrincipal(new ClaimsIdentity([new Claim("user_id", "7")], "audit"))
                }
            }
        };
        Require(Status(await controller.GetMyQuota(CancellationToken.None)) == 503,
            "quota read timeout maps to a safe 503 response");
        Require(Status(await controller.ConfirmDemoPayment(new FashionAI.Core.DTOs.Vip.ConfirmDemoPaymentRequest
            {
                PaymentId = Guid.NewGuid(),
                PackageId = "starter",
                PaymentMethod = "qr"
            }, CancellationToken.None)) == 503,
            "demo quota update timeout maps to a safe 503 response");
    }

    private static AppDbContext Context() => new(new DbContextOptionsBuilder<AppDbContext>().UseSqlServer(_connection).Options);
    private static void Require(bool condition, string description)
    {
        if (!condition) throw new InvalidOperationException($"FAIL: {description}");
        Console.WriteLine($"PASS: {description}");
    }
    private static async Task<int> UserAsync(string label, bool oneCredit = true)
    {
        await using var db = Context();
        var user = new User { Username = $"audit_{label}_{Suffix}", Email = $"audit_{label}_{Suffix}@example.invalid", PasswordHash = "audit-fixture-disabled" };
        db.Users.Add(user);
        await db.SaveChangesAsync();
        if (oneCredit)
        {
            db.AiCreditTransactions.AddRange(
                new AiCreditTransaction { UserId = user.Id, CreditChange = 2, Reason = "Tặng 2 lượt AI miễn phí khi tạo tài khoản" },
                new AiCreditTransaction { UserId = user.Id, CreditChange = -1, Reason = "Audit fixture prior usage" });
            await db.SaveChangesAsync();
        }
        return user.Id;
    }
    private static async Task<int> BalanceAsync(int userId)
    {
        await using var db = Context();
        return await db.AiCreditTransactions.Where(t => t.UserId == userId).SumAsync(t => t.CreditChange);
    }
    private static AiRecommendationController Controller(int userId, AppDbContext db, FakeAi ai, IVipService? vip = null)
    {
        var controller = new AiRecommendationController(ai,
            new AiHistoryService(db, EnvironmentStub, NullLogger<AiHistoryService>.Instance),
            vip ?? new VipService(db), new NoRanking(), EnvironmentStub, NullLogger<AiRecommendationController>.Instance);
        controller.ControllerContext = new ControllerContext
        {
            HttpContext = new DefaultHttpContext
            {
                User = new ClaimsPrincipal(new ClaimsIdentity([new Claim("user_id", userId.ToString())], "audit")),
                RequestServices = new ServiceCollection().BuildServiceProvider()
            }
        };
        return controller;
    }
    private static int Status(IActionResult result) => ((ObjectResult)result).StatusCode ?? 200;
    private static Task<IActionResult> Recommend(AiRecommendationController controller, CancellationToken token = default) =>
        controller.GetRecommendations(new RecommendationQuery(Source: "csv"), token);

    private static async Task OneCreditOverlapAsync()
    {
        var userId = await UserAsync("overlap");
        await using var firstDb = Context();
        await using var secondDb = Context();
        var entered = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var release = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var ai = new FakeAi(async token => { entered.TrySetResult(); await release.Task.WaitAsync(token); return Response(); });
        var first = Recommend(Controller(userId, firstDb, ai));
        await entered.Task.WaitAsync(TimeSpan.FromSeconds(15));
        try
        {
            var second = await Recommend(Controller(userId, secondDb, ai)).WaitAsync(TimeSpan.FromSeconds(15));
            Require(Status(second) == 402 && ai.Calls == 1, "two overlapping requests / one credit: second is 402 and only one AI invocation");
            Require(firstDb.Database.CurrentTransaction is null && await BalanceAsync(userId) == 0,
                "credit reserved before AI; no SQL transaction held across AI execution");
        }
        finally { release.TrySetResult(); }
        Require(Status(await first) == 200 && await BalanceAsync(userId) == 0, "successful recommendation consumes exactly one credit");
        await using var verification = Context();
        Require(await verification.AiCreditTransactions.AnyAsync(t => t.UserId == userId && t.RequestId != null),
            "successful reservation finalized with history request ID");
    }

    private static async Task FailedAndCancelledAiAsync()
    {
        foreach (var mode in new[] { "failure", "empty", "cancellation", "unexpected", "analysis" })
        {
            var userId = await UserAsync(mode);
            await using var db = Context();
            using var cancellation = new CancellationTokenSource();
            var ai = new FakeAi(token => mode switch
            {
                "failure" or "analysis" => Task.FromException<AiRecommendationResponse>(new AiServiceException(HttpStatusCode.BadGateway, "test_failure", "Fixture AI failure")),
                "empty" => Task.FromResult(Response(empty: true)),
                "unexpected" => Task.FromException<AiRecommendationResponse>(new InvalidOperationException("Fixture unhandled AI error")),
                _ => CancelAsync(cancellation)
            });
            try
            {
                var controller = Controller(userId, db, ai);
                var result = mode == "analysis"
                    ? await controller.AnalyzeAndRecommend(new AnalyzeRecommendationForm { Bust = 90, Waist = 70, Hip = 95 }, cancellation.Token)
                    : await Recommend(controller, cancellation.Token);
                Require(Status(result) == (mode == "empty" ? 200 : 502), $"{mode}: expected response");
            }
            catch (OperationCanceledException) when (mode == "cancellation") { }
            catch (InvalidOperationException) when (mode == "unexpected") { }
            Require(await BalanceAsync(userId) == 1, $"{mode}: pending credit refunded including request cancellation");
        }
    }
    private static Task<AiRecommendationResponse> CancelAsync(CancellationTokenSource source)
    {
        source.Cancel();
        return Task.FromCanceled<AiRecommendationResponse>(source.Token);
    }

    private static async Task WelcomeOverlapAsync()
    {
        var userId = await UserAsync("welcome", oneCredit: false);
        await using var holder = Context();
        await using var transaction = await holder.Database.BeginTransactionAsync();
        var resource = $"FashionAI:AiQuota:{userId}";
        await holder.Database.ExecuteSqlInterpolatedAsync($"EXEC sys.sp_getapplock @Resource={resource}, @LockMode='Exclusive', @LockOwner='Transaction';");
        var tasks = Enumerable.Range(0, 8).Select(async i =>
        {
            await using var db = Context();
            var vip = new VipService(db);
            if (i < 4) return await vip.TryReserveAiQuotaAsync(userId, CancellationToken.None);
            await vip.EnsureWelcomeQuotaAsync(userId, CancellationToken.None);
            return (int?)null;
        }).ToArray();
        await transaction.CommitAsync();
        var reservations = await Task.WhenAll(tasks);
        await using var verification = Context();
        Require(await verification.AiCreditTransactions.CountAsync(t => t.UserId == userId && t.CreditChange == 2) == 1,
            "concurrent welcome/check/reserve calls grant welcome credits exactly once");
        Require(reservations.Count(id => id.HasValue) == 2 && await BalanceAsync(userId) == 0,
            "concurrent welcome requests permit exactly two reservations, never a negative balance");
    }

    private static async Task FinalizationAndFailureBoundariesAsync()
    {
        var userId = await UserAsync("idempotent");
        await using var db = Context();
        var vip = new VipService(db);
        var reservation = (await vip.TryReserveAiQuotaAsync(userId, CancellationToken.None))!.Value;
        await vip.RefundAiQuotaAsync(userId, reservation, CancellationToken.None);
        await vip.RefundAiQuotaAsync(userId, reservation, CancellationToken.None);
        Require(await BalanceAsync(userId) == 1, "repeated refund restores only the reserved debit");
        reservation = (await vip.TryReserveAiQuotaAsync(userId, CancellationToken.None))!.Value;
        await vip.FinalizeAiQuotaAsync(userId, reservation, null, CancellationToken.None);
        await vip.FinalizeAiQuotaAsync(userId, reservation, null, CancellationToken.None);
        await vip.RefundAiQuotaAsync(userId, reservation, CancellationToken.None);
        Require(await BalanceAsync(userId) == 0, "repeated finalize and late refund cannot duplicate or reverse a finalized charge");

        var failureUserId = await UserAsync("dbfailure");
        foreach (var stage in new[] { "reserve", "finalize", "refund" })
        {
            await using var stageDb = Context();
            var ai = new FakeAi(_ => Task.FromResult(Response(empty: stage == "refund")));
            var faulty = new FaultingVip(new VipService(stageDb), stage);
            var result = await Recommend(Controller(failureUserId, stageDb, ai, faulty));
            Require(Status(result) == 503, $"quota {stage} database exception returns safe 503 envelope");
            if (stage == "reserve") Require(ai.Calls == 0, "quota database outage fails closed before AI even for CSV fallback");
            if (stage == "finalize") Require(await BalanceAsync(failureUserId) == 1, "finalize failure refunds the pending debit");
            if (stage == "refund" && faulty.ReservationId.HasValue)
                await vip.RefundAiQuotaAsync(failureUserId, faulty.ReservationId.Value, CancellationToken.None);
        }
    }

    private static async Task DataReferencesAsync()
    {
        var userId = await UserAsync("references");
        await using var db = Context();
        var merchant = new Merchant { OwnerUserId = userId, ShopName = "Audit fixture", Status = "approved" };
        var category = new ProductCategory { Name = $"Audit fixture {Suffix}", Code = $"audit_{Suffix}" };
        var externalA = new ExternalProduct { Source = "shopee", SourceProductCode = $"shared_{Suffix}", Name = "A", ProductUrl = "https://example.invalid/a" };
        var externalB = new ExternalProduct { Source = "lazada", SourceProductCode = externalA.SourceProductCode, Name = "B", ProductUrl = "https://example.invalid/b" };
        db.AddRange(merchant, category, externalA, externalB);
        await db.SaveChangesAsync();
        var product = new Product { MerchantId = merchant.Id, CategoryId = category.Id, Name = "Audit product", ExternalUrl = "https://example.invalid/product" };
        db.Products.Add(product);
        await db.SaveChangesAsync();
        db.ProductImages.Add(new ProductImage { ProductId = product.Id, ImageUrl = "/audit-fixture.jpg" });
        await db.SaveChangesAsync();
        var history = new AiHistoryService(db, EnvironmentStub, NullLogger<AiHistoryService>.Instance);
        var privateImagePath = $"uploads/analyses/{userId}/{Guid.NewGuid():N}.jpg";
        var requestId = await history.SaveRecommendationRunAsync(userId, privateImagePath, null, null, null,
            Response() with { Items = [Item(product.Id.ToString(), "sql_server", null, 1), Item(externalA.SourceProductCode, "external", "shopee", 2), Item(externalB.SourceProductCode, "external", "lazada", 3)] });
        var otherUserId = await UserAsync("other_owner");
        Require(await history.GetHistoryImagePathAsync(userId, requestId) == privateImagePath,
            "analysis image path is available to the owning user's history only");
        Require(await history.GetHistoryImagePathAsync(otherUserId, requestId) is null,
            "a different user cannot retrieve a private history image path");
        var runId = await db.AiRecommendationRuns.Where(r => r.RequestId == requestId).Select(r => r.Id).SingleAsync();
        var internalItem = await db.AiRecommendationItems.SingleAsync(i => i.RunId == runId && i.ProductId == product.Id);
        db.AiFeedback.Add(new AiFeedback { UserId = userId, RunId = runId, ItemId = internalItem.Id, Rating = 5 });
        db.AiRecommendationEvents.Add(new AiRecommendationEvent { UserId = userId, RunId = runId, ItemId = internalItem.Id, EventType = "click" });
        await db.SaveChangesAsync();
        var linkedIds = await db.AiRecommendationItems.Where(i => i.RunId == runId && i.ExternalProductId != null).OrderBy(i => i.Rank).Select(i => i.ExternalProductId).ToListAsync();
        Require(linkedIds.SequenceEqual(new int?[] { externalA.Id, externalB.Id }), "identical external product codes resolve by marketplace/source and code");
        Require(await new MerchantProductService(db).DeleteProductAsync(userId, product.Id, CancellationToken.None), "merchant deletion succeeds with AI history, feedback and event references");
        var retained = await db.Products.AsNoTracking().SingleAsync(p => p.Id == product.Id);
        Require(!retained.IsAvailable && retained.Status == "inactive" && await db.ProductImages.AnyAsync(i => i.ProductId == product.Id),
            "merchant deletion retains product and images with inactive status");
        Require((await history.GetHistoryDetailAsync(userId, requestId)) is not null, "history remains readable after merchant deletion");

        var tempUploadsRoot = Path.Combine(Path.GetTempPath(), $"fashionai-catalog-test-{Suffix}");
        try
        {
            var catalogService = new FashionAI.Infrastructure.Catalog.CatalogProductService(db, tempUploadsRoot);
            var tinyPng = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=";
            var savedCatalog = await catalogService.SaveAsync(null, userId, new FashionAI.Core.Catalog.SaveCatalogProductRequest
            {
                Name = "Catalog studio product",
                Sku = $"CAT-{Suffix}",
                Price = 250000m,
                Stock = 5,
                CategoryId = category.Id,
                ImageUrl = tinyPng,
                Style = "Minimalist",
                Marketplace = "Shopee",
                StoreUrl = "https://shopee.vn/audit-fixture",
                ImageUsageConfirmed = true,
                Color = "#e9e4de",
                Status = "Đang bán",
                IsActive = true,
                Tags = ["minimal"]
            }, CancellationToken.None);
            var storedImage = await db.ProductImages.AsNoTracking().Where(i => i.ProductId == savedCatalog.Id).Select(i => i.ImageUrl).SingleAsync();
            Require(storedImage.StartsWith("/uploads/products/", StringComparison.Ordinal) && savedCatalog.ImageUrl!.Contains("/uploads/products/", StringComparison.Ordinal),
                "CatalogProductService stores raster uploads under /uploads/products and resolves public URL");
            var otherMerchant = new Merchant { OwnerUserId = otherUserId, ShopName = "Other merchant", Status = "approved" };
            db.Merchants.Add(otherMerchant);
            await db.SaveChangesAsync();
            Require((await catalogService.ListByMerchantAsync(userId, CancellationToken.None)).Any(p => p.Id == savedCatalog.Id) &&
                    !(await catalogService.ListByMerchantAsync(otherUserId, CancellationToken.None)).Any(p => p.Id == savedCatalog.Id),
                "CatalogProductService.ListByMerchantAsync isolates products per merchant");
            var catalogHistoryId = await history.SaveRecommendationRunAsync(userId, null, null, null, null,
                Response() with { Items = [Item(savedCatalog.Id.ToString(), "sql_server", null, 1)] });
            await catalogService.DeleteAsync(savedCatalog.Id, userId, CancellationToken.None);
            var softDeleted = await db.Products.AsNoTracking().SingleAsync(p => p.Id == savedCatalog.Id);
            Require(!softDeleted.IsAvailable && softDeleted.Status == "inactive" &&
                    !(await catalogService.ListAsync(CancellationToken.None)).Any(p => p.Id == savedCatalog.Id) &&
                    (await catalogService.ListByMerchantAsync(userId, CancellationToken.None)).Any(p => p.Id == savedCatalog.Id && !p.IsActive) &&
                    (await history.GetHistoryDetailAsync(userId, catalogHistoryId)) is not null,
                "CatalogProductService.DeleteAsync soft-deletes referenced products while hiding them from public list and keeping merchant/history visibility");
        }
        finally
        {
            if (Directory.Exists(tempUploadsRoot)) Directory.Delete(tempUploadsRoot, recursive: true);
        }
    }

    private static async Task RefreshRotationSqlAsync()
    {
        var user = new User
        {
            Username = $"audit_refresh_{Suffix}",
            Email = $"audit_refresh_{Suffix}@example.invalid",
            PasswordHash = "audit-fixture-disabled"
        };
        var expiresAt = DateTime.UtcNow.AddDays(1);
        var originalSessionId = Guid.NewGuid();
        await using (var seed = Context())
        {
            seed.Users.Add(user);
            await seed.SaveChangesAsync();
            seed.UserSessions.Add(new UserSession
            {
                SessionId = originalSessionId,
                UserId = user.Id,
                ExpiresAt = expiresAt
            });
            await seed.SaveChangesAsync();
        }

        var rotations = await Task.WhenAll(Enumerable.Range(0, 8).Select(async _ =>
        {
            await using var db = Context();
            return await new AccountManagementRepository(db).RotateSessionAsync(originalSessionId,
                new UserSession { SessionId = Guid.NewGuid(), UserId = user.Id, ExpiresAt = expiresAt },
                DateTime.UtcNow, CancellationToken.None);
        }));
        Require(rotations.Count(result => result) == 1, "SQL conditional rotation allows exactly one of eight concurrent refreshes");
        await using var verify = Context();
        var sessions = await verify.UserSessions.AsNoTracking().Where(session => session.UserId == user.Id).ToListAsync();
        Require(sessions.Count == 2 && sessions.Count(session => session.RevokedAt.HasValue) == 1 && sessions.Count(session => session.RevokedAt == null) == 1,
            "SQL refresh rotation leaves one revoked session and one active replacement");
        Require(sessions[0].ExpiresAt == sessions[1].ExpiresAt,
            "SQL refresh rotation preserves the original absolute expiration");
        Require(!await new AccountManagementRepository(verify).RotateSessionAsync(originalSessionId,
                new UserSession { SessionId = Guid.NewGuid(), UserId = user.Id, ExpiresAt = expiresAt },
                DateTime.UtcNow, CancellationToken.None),
            "SQL refresh rotation rejects reuse of the revoked session");
    }

    private static async Task SessionLogoutSqlAsync()
    {
        var userId = await UserAsync("logout_sessions", oneCredit: false);
        var currentId = Guid.NewGuid();
        var otherId = Guid.NewGuid();
        var expiresAt = DateTime.UtcNow.AddDays(1);
        await using (var seed = Context())
        {
            seed.UserSessions.AddRange(
                new UserSession { UserId = userId, SessionId = currentId, ExpiresAt = expiresAt },
                new UserSession { UserId = userId, SessionId = otherId, ExpiresAt = expiresAt });
            await seed.SaveChangesAsync();
        }

        await using var db = Context();
        var repository = new AccountManagementRepository(db);
        Require(await repository.RevokeSessionAsync(userId, currentId, DateTime.UtcNow, CancellationToken.None),
            "logout revokes the exact current session");
        Require(!await repository.RevokeSessionAsync(userId, currentId, DateTime.UtcNow, CancellationToken.None),
            "repeated logout cannot revoke a replaced session twice");
        var sessions = await db.UserSessions.AsNoTracking().Where(session => session.UserId == userId).ToListAsync();
        Require(sessions.Single(session => session.SessionId == currentId).RevokedAt.HasValue &&
                sessions.Single(session => session.SessionId == otherId).RevokedAt is null,
            "logout keeps other device sessions active");
        var publicUserId = await db.Users.Where(user => user.Id == userId).Select(user => user.PublicId).SingleAsync();
        Require(!await repository.IsSessionActiveAsync(publicUserId, currentId, CancellationToken.None),
            "logged-out access tokens fail the active-session check");
        Require(!await repository.RotateSessionAsync(currentId,
                new UserSession { UserId = userId, ExpiresAt = expiresAt }, DateTime.UtcNow, CancellationToken.None),
            "logged-out sessions cannot be rotated by a refresh token");
    }

    private static RankedProduct Item(string code = "audit-csv", string source = "csv", string? marketplace = "hm", int rank = 1) =>
        new(code, source, marketplace, "Audit fixture", "tops", new ProductAttributes("top", null, null, "fixture", [], []),
            100, "VND", null, null, "in_stock", null, null, $"{source}:{marketplace}:{code}", rank, .5, "Fixture", new Dictionary<string, double>());
    private static AiRecommendationResponse Response(bool empty = false) =>
        new("1", "audit-fixture", "ok", 1, empty ? 0 : 1, 1, [], new CatalogStatus(), "unknown", "unknown", false, false, null, empty ? [] : [Item()]);
    private sealed class NoRanking : IRecommendationFeedbackRanking
    {
        public Task<AiRecommendationResponse> ApplyAsync(int userId, AiRecommendationResponse response, CancellationToken cancellationToken) => Task.FromResult(response);
    }
    private sealed class FakeAi(Func<CancellationToken, Task<AiRecommendationResponse>> invoke) : IAiRecommendationService
    {
        public int Calls;
        private Task<AiRecommendationResponse> Run(CancellationToken token) { Interlocked.Increment(ref Calls); return invoke(token); }
        public Task<AiRecommendationResponse> GetRecommendationsAsync(UserPreferences? preferences = null, ProductFilters? filters = null, string? bodyShape = "unknown", string source = "all", string? marketplace = null, int limit = 1000, CancellationToken cancellationToken = default, int topN = 3) => Run(cancellationToken);
        public Task<AiRecommendationResponse> AnalyzeAndRecommendAsync(Stream? imageStream = null, string? fileName = null, string? contentType = null, BodyMeasurements? measurements = null, UserPreferences? preferences = null, ProductFilters? filters = null, string source = "all", string? marketplace = null, int limit = 1000, CancellationToken cancellationToken = default, int topN = 3) => Run(cancellationToken);
        public Task<AiTryOn2DStatusResponse> GetTryOn2DStatusAsync(CancellationToken cancellationToken = default) => throw new NotSupportedException();
        public Task<AiTryOn2DResponse> GenerateTryOn2DAsync(Stream personStream, string personFileName, string personContentType, Stream? garmentStream = null, string? garmentFileName = null, string? garmentContentType = null, string? garmentImageUrl = null, string category = "auto", string? garmentName = null, string? hfToken = null, CancellationToken cancellationToken = default) => throw new NotSupportedException();
        public Task<object?> GetTryOn3DStatusAsync(CancellationToken cancellationToken = default) => throw new NotSupportedException();
        public Task<object?> GenerateTryOn3DAsync(Stream? garmentStream = null, string? garmentFileName = null, string? garmentContentType = null, string? garmentImageUrl = null, string category = "auto", string? garmentName = null, string bodyShape = "hourglass", CancellationToken cancellationToken = default) => throw new NotSupportedException();
    }
    private sealed class FaultingVip(IVipService inner, string stage) : IVipService
    {
        public int? ReservationId;
        public Task<IReadOnlyList<FashionAI.Core.DTOs.Vip.VipPlanDto>> GetPlansAsync(CancellationToken token) => inner.GetPlansAsync(token);
        public Task<FashionAI.Core.DTOs.Vip.UserAiQuotaDto> GetUserQuotaAsync(int id, CancellationToken token) => inner.GetUserQuotaAsync(id, token);
        public Task<FashionAI.Core.DTOs.Vip.ConfirmDemoPaymentResponse> ConfirmDemoPaymentAsync(int id, FashionAI.Core.DTOs.Vip.ConfirmDemoPaymentRequest request, CancellationToken token) => inner.ConfirmDemoPaymentAsync(id, request, token);
        public Task EnsureWelcomeQuotaAsync(int id, CancellationToken token) => inner.EnsureWelcomeQuotaAsync(id, token);
        public async Task<int?> TryReserveAiQuotaAsync(int id, CancellationToken token)
        {
            if (stage == "reserve") throw new DbUpdateException("Fixture database unavailable");
            return ReservationId = await inner.TryReserveAiQuotaAsync(id, token);
        }
        public Task FinalizeAiQuotaAsync(int id, int reservation, int? request, CancellationToken token) => stage == "finalize" ? throw new DbUpdateException("Fixture database unavailable") : inner.FinalizeAiQuotaAsync(id, reservation, request, token);
        public Task RefundAiQuotaAsync(int id, int reservation, CancellationToken token) => stage == "refund" ? throw new DbUpdateException("Fixture database unavailable") : inner.RefundAiQuotaAsync(id, reservation, token);
    }
    private sealed class TimeoutVip : IVipService
    {
        public Task<IReadOnlyList<FashionAI.Core.DTOs.Vip.VipPlanDto>> GetPlansAsync(CancellationToken token) => throw new TimeoutException();
        public Task<FashionAI.Core.DTOs.Vip.UserAiQuotaDto> GetUserQuotaAsync(int id, CancellationToken token) => throw new TimeoutException();
        public Task<FashionAI.Core.DTOs.Vip.ConfirmDemoPaymentResponse> ConfirmDemoPaymentAsync(int id, FashionAI.Core.DTOs.Vip.ConfirmDemoPaymentRequest request, CancellationToken token) => throw new TimeoutException();
        public Task EnsureWelcomeQuotaAsync(int id, CancellationToken token) => throw new TimeoutException();
        public Task<int?> TryReserveAiQuotaAsync(int id, CancellationToken token) => throw new TimeoutException();
        public Task FinalizeAiQuotaAsync(int id, int reservation, int? request, CancellationToken token) => throw new TimeoutException();
        public Task RefundAiQuotaAsync(int id, int reservation, CancellationToken token) => throw new TimeoutException();
    }
    private sealed class TestEnvironment : IWebHostEnvironment
    {
        public string ApplicationName { get; set; } = "AuditRegressions";
        public string EnvironmentName { get; set; } = "Development";
        public string ContentRootPath { get; set; } = Directory.GetCurrentDirectory();
        public IFileProvider ContentRootFileProvider { get; set; } = new NullFileProvider();
        public string WebRootPath { get; set; } = Directory.GetCurrentDirectory();
        public IFileProvider WebRootFileProvider { get; set; } = new NullFileProvider();
    }
}
