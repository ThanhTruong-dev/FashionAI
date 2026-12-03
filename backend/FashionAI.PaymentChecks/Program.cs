using FashionAI.Core.DTOs.Vip;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using FashionAI.Infrastructure.Services;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;

if (args.Contains("--campaign-completion"))
{
    await CampaignCompletionChecks.RunAsync();
    return;
}

var settings = Options.Create(new SePayOptions
{
    BankCode = "VCB", AccountNumber = "0000000000", AccountName = "TEST ONLY",
    WebhookApiKey = new string('x', 48), Mode = "test"
});
var cs = Environment.GetEnvironmentVariable("PAYMENT_TEST_CONNECTION");
var options = new DbContextOptionsBuilder<AppDbContext>().UseSqlServer(cs ?? "Server=localhost;Database=fashionai_test_payments;Integrated Security=True;TrustServerCertificate=True").Options;
AppDbContext Context() => new(options);
SePayPaymentService Service(AppDbContext db) => new(db, new VipService(db), settings);
await using (var db = Context())
{
    _ = db.Model; // Also validates all EF mappings without opening a connection.
    var service = Service(db);
    Check(service.AuthenticateWebhook("Apikey " + settings.Value.WebhookApiKey), "valid webhook key");
    Check(!service.AuthenticateWebhook("Bearer " + settings.Value.WebhookApiKey), "wrong authentication scheme");
    Check(!service.AuthenticateWebhook("Apikey invalid"), "invalid webhook key");
    await service.HandleWebhookAsync(new SePayWebhookRequest { Id = 0, AccountNumber = "SAMPLE",
        TransferType = "in", TransferAmount = 29000 }, default);
    var code = "FA" + Guid.NewGuid().ToString("N").ToUpperInvariant();
    Check(SePayPaymentService.ExtractOrderCode(null, "BANK " + code + " PAYMENT") == code, "bank transfer content parsing");
    Check(SePayPaymentService.ExtractOrderCode(code, code) == code, "same code in both fields");
    Check(SePayPaymentService.ExtractOrderCode(code, "FA" + Guid.NewGuid().ToString("N")) is null, "ambiguous reference rejected");
    Check(SePayPaymentService.ExtractOrderCode(null, code + "0") is null, "partial reference rejected");
    var replayOrder = new PaymentOrder { AccountNumber = "0000000000", Amount = 29000,
        CreatedAt = DateTime.UtcNow.AddMinutes(-20), ExpiresAt = DateTime.UtcNow.AddMinutes(-10) };
    var timelyTransfer = new SePayWebhookRequest { AccountNumber = "0000000000", TransferType = "in", TransferAmount = 29000,
        TransactionDate = DateTime.UtcNow.AddMinutes(-15).AddHours(7).ToString("yyyy-MM-dd HH:mm:ss") };
    Check(SePayPaymentService.GetOutcome(timelyTransfer, replayOrder) == "Paid", "delayed webhook accepts transfer made before expiry");
    var lateTransfer = new SePayWebhookRequest { AccountNumber = "0000000000", TransferType = "in", TransferAmount = 29000,
        TransactionDate = DateTime.UtcNow.AddMinutes(-5).AddHours(7).ToString("yyyy-MM-dd HH:mm:ss") };
    Check(SePayPaymentService.GetOutcome(lateTransfer, replayOrder) == "ExpiredOrder", "late bank transfer still rejected");
    var invalidDate = new SePayWebhookRequest { AccountNumber = "0000000000", TransferType = "in", TransferAmount = 29000, TransactionDate = "invalid" };
    Check(SePayPaymentService.GetOutcome(invalidDate, replayOrder) == "InvalidTransactionDate", "invalid bank timestamp rejected");
    var apiSettings = Options.Create(new SePayOptions { Mode = "live", ApiToken = "fake-unit-test-token" });
    const string apiPayload = """
        {"status":200,"messages":{"success":true},"transaction":{"id":"100394851","account_number":"0000000000",
        "transaction_date":"2026-11-18 01:13:00","transaction_content":"FA2189A6461F064C138EBD9757AFD9F19E",
        "amount_in":"29000.00","amount_out":"0.00","code":null}}
        """;
    using var apiHttp = new HttpClient(new SePayHttpStub(apiPayload));
    var reader = new SePayTransactionReader(apiHttp, apiSettings);
    var apiTransaction = await reader.GetTransactionAsync(100394851, default);
    Check(apiTransaction.Id == 100394851 && apiTransaction.TransferAmount == 29000 && apiTransaction.TransferType == "in", "SePay API numeric string mapping");
    try { await reader.GetTransactionAsync(999, default); throw new Exception("Mismatched API transaction was accepted."); }
    catch (PaymentException error) { Check(error.StatusCode == 502, "API transaction ID must match request"); }
    using var outgoingHttp = new HttpClient(new SePayHttpStub(apiPayload.Replace("\"amount_out\":\"0.00\"", "\"amount_out\":\"29000.00\"")));
    try { await new SePayTransactionReader(outgoingHttp, apiSettings).GetTransactionAsync(100394851, default); throw new Exception("Outgoing API transaction was accepted."); }
    catch (PaymentException error) { Check(error.StatusCode == 409, "outgoing API payment rejected"); }
    using var unauthorizedHttp = new HttpClient(new SePayHttpStub("{}", System.Net.HttpStatusCode.Unauthorized));
    try { await new SePayTransactionReader(unauthorizedHttp, apiSettings).GetTransactionAsync(100394851, default); throw new Exception("Invalid API token was accepted."); }
    catch (PaymentException error) { Check(error.StatusCode == 502, "API credential failure handled safely"); }
    Console.WriteLine("PASS: authentication, exact reference parsing, EF model validation.");
}
if (cs is null)
{
    Console.WriteLine("SQL integration checks skipped: set PAYMENT_TEST_CONNECTION to a NEW local fashionai_test_payments_* database.");
    return;
}
var connection = new SqlConnectionStringBuilder(cs);
if (!connection.InitialCatalog.StartsWith("fashionai_test_payments_", StringComparison.Ordinal) ||
    !new[] { "localhost", "localhost,1433", "127.0.0.1,1433", "lpc:localhost" }.Contains(connection.DataSource, StringComparer.OrdinalIgnoreCase))
    throw new InvalidOperationException("Only an isolated local fashionai_test_payments_* database is allowed.");
await using (var db = Context())
{
    if (await db.Database.CanConnectAsync()) throw new InvalidOperationException("Use a new test database; existing databases are preserved.");
    await db.Database.EnsureCreatedAsync();
    db.Users.Add(new User { Username = "payment_check", Email = "payments@example.test", PasswordHash = "TEST_ONLY" });
    await db.SaveChangesAsync();
}
int userId;
await using (var db = Context()) userId = await db.Users.Select(x => x.Id).SingleAsync();
var request = new CreatePaymentRequest { RequestId = Guid.NewGuid(), PackageCode = "starter" };
async Task<PaymentOrderDto> Create() { await using var db = Context(); return await Service(db).CreateAsync(userId, request, default); }
var created = await Task.WhenAll(Create(), Create());
var order = created[0];
Check(created.All(x => x.Id == order.Id), "concurrent creation is idempotent");
Check(order.Amount == 29000 && order.Credits == 10, "server-side price and credit snapshot");
Check(order.QrUrl.Contains("amount=29000") && order.QrUrl.Contains(order.Code), "QR uses order amount and code");
await using (var db = Context())
{
    try { await Service(db).GetAsync(userId + 1, order.Id, default); throw new Exception("Order ownership not checked."); }
    catch (PaymentException error) { Check(error.StatusCode == 404, "order ownership"); }
    var plan = await db.VipPlans.SingleAsync(); plan.DemoPrice = 999999; plan.CreditsPerPeriod = 999;
    await db.SaveChangesAsync();
}
SePayWebhookRequest Webhook(long id, decimal amount = 29000, string account = "0000000000", string type = "in", string? content = null) =>
    new() { Id = id, AccountNumber = account, TransferType = type, TransferAmount = amount, Content = content ?? order.Code };
async Task Receive(SePayWebhookRequest payload) { await using var db = Context(); await Service(db).HandleWebhookAsync(payload, default); }
await Receive(Webhook(1, 1));
await Receive(Webhook(2, 30000));
await Receive(Webhook(3, account: "wrong"));
await Receive(Webhook(4, type: "out"));
await Receive(Webhook(5, content: "UNKNOWN"));
await using (var db = Context()) Check(!await db.AiCreditTransactions.AnyAsync(), "invalid transfers do not grant credits");
await Task.WhenAll(Receive(Webhook(6)), Receive(Webhook(6)), Receive(Webhook(7)));
await using (var db = Context())
{
    Check(await db.AiCreditTransactions.CountAsync() == 1, "duplicate/concurrent delivery grants credits once");
    Check(await db.AiCreditTransactions.SumAsync(x => x.CreditChange) == 10, "grant uses original snapshot");
    Check(await db.VipSubscriptions.CountAsync() == 1, "one subscription");
    Check(await db.SePayTransactions.CountAsync() == 7, "all unique deliveries audited");
    Check((await Service(db).GetAsync(userId, order.Id, default)).Status == "Paid", "paid status persisted");
}
var expiredRequest = new CreatePaymentRequest { RequestId = Guid.NewGuid(), PackageCode = "starter" };
PaymentOrderDto expired;
await using (var db = Context())
{
    expired = await Service(db).CreateAsync(userId, expiredRequest, default);
    (await db.PaymentOrders.SingleAsync(x => x.Id == expired.Id)).ExpiresAt = DateTime.UtcNow.AddMinutes(-1);
    await db.SaveChangesAsync();
}
await Receive(new SePayWebhookRequest { Id = 8, AccountNumber = "0000000000", TransferType = "in", TransferAmount = expired.Amount, Code = expired.Code });
await using (var db = Context())
{
    Check(await db.AiCreditTransactions.CountAsync() == 1, "late payment not automatically credited");
    Check((await Service(db).GetAsync(userId, expired.Id, default)).Status == "Expired", "expired status");
}
settings.Value.Mode = "live";
PaymentOrderDto liveOrder;
await using (var db = Context())
    liveOrder = await Service(db).CreateAsync(userId, new CreatePaymentRequest { RequestId = Guid.NewGuid(), PackageCode = "starter" }, default);
var verifiedLive = new SePayWebhookRequest { Id = 10, AccountNumber = "0000000000", TransferType = "in",
    TransferAmount = liveOrder.Amount, Content = liveOrder.Code,
    TransactionDate = DateTime.UtcNow.AddHours(7).ToString("yyyy-MM-dd HH:mm:ss") };
var verifiedReader = new VerifiedTransactionStub(verifiedLive);
await using (var db = Context())
{
    var reconcile = new PaymentReconciliationService(db, Service(db), verifiedReader, settings);
    try { await reconcile.ReconcileAsync(userId + 1, liveOrder.Id, 10, default); throw new Exception("Reconciliation ownership was not checked."); }
    catch (PaymentException error) { Check(error.StatusCode == 404 && verifiedReader.Requests == 0, "reconciliation ownership checked before contacting SePay"); }
    var wrongReader = new VerifiedTransactionStub(new SePayWebhookRequest { Id = 10, Content = "UNRELATED" });
    try { await new PaymentReconciliationService(db, Service(db), wrongReader, settings).ReconcileAsync(userId, liveOrder.Id, 10, default); throw new Exception("Wrong-order reconciliation was accepted."); }
    catch (PaymentException error) { Check(error.StatusCode == 409, "API transaction for another order rejected"); }
}
async Task Reconcile()
{
    await using var db = Context();
    await new PaymentReconciliationService(db, Service(db), verifiedReader, settings).ReconcileAsync(userId, liveOrder.Id, 10, default);
}
await Task.WhenAll(Reconcile(), Reconcile(), Receive(verifiedLive));
await using (var db = Context())
{
    Check(await db.AiCreditTransactions.CountAsync() == 2, "concurrent reconciliation and webhook grant once");
    Check(await db.SePayTransactions.CountAsync(x => x.Mode == "live" && x.Id == 10) == 1, "API and webhook share transaction deduplication");
    Check((await Service(db).GetAsync(userId, liveOrder.Id, default)).Status == "Paid", "API-verified payment persisted");
}
Console.WriteLine("PASS: SQL ownership, prices, expiry, invalid transfers, concurrent delivery, API reconciliation ownership and API/webhook deduplication. Test database preserved.");
static void Check(bool condition, string name) { if (!condition) throw new Exception("FAIL: " + name); }

sealed class SePayHttpStub(string json, System.Net.HttpStatusCode status = System.Net.HttpStatusCode.OK) : HttpMessageHandler
{
    protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
    {
        if (request.Method != HttpMethod.Get || request.RequestUri?.Host != "my.sepay.vn" ||
            request.Headers.Authorization?.Scheme != "Bearer") throw new Exception("Unexpected SePay API request.");
        return Task.FromResult(new HttpResponseMessage(status) { Content = new StringContent(json, System.Text.Encoding.UTF8, "application/json") });
    }
}

sealed class VerifiedTransactionStub(SePayWebhookRequest payload) : ISePayTransactionReader
{
    private int _requests;
    public int Requests => _requests;
    public Task<SePayWebhookRequest> GetTransactionAsync(long transactionId, CancellationToken ct)
    {
        Interlocked.Increment(ref _requests);
        return Task.FromResult(payload);
    }
}
