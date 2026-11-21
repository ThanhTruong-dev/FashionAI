using System.Text.Json;
using FashionAI.Core.DTOs.Vip;
using FashionAI.Infrastructure.Data;
using FashionAI.Infrastructure.Services;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;

// Local operator tool: fetch a real transaction from SePay, then apply the same
// validation and idempotent processing as the webhook. No raw payloads or secrets are printed.
if (args.Length != 2 || !long.TryParse(args[1], out var transactionId) || transactionId <= 0)
{
    Console.Error.WriteLine("Usage (from repository root): dotnet run --project backend/FashionAI.PaymentReconcile -- ORDER_CODE SEPAY_TRANSACTION_ID");
    return 1;
}
var repoRoot = Directory.GetCurrentDirectory();
var settingsPath = Path.Combine(repoRoot, ".local", "sepay.json");
var tokenPath = Path.Combine(repoRoot, ".local", "sepay-api-token.txt");
if (!File.Exists(settingsPath)) { Console.Error.WriteLine("Missing .local/sepay.json. Run from the repository root."); return 1; }
var settings = JsonSerializer.Deserialize<SePayOptions>(await File.ReadAllTextAsync(settingsPath), new JsonSerializerOptions(JsonSerializerDefaults.Web));
if (settings is null || settings.Mode != "live") { Console.Error.WriteLine("Live configuration is required."); return 1; }
settings.ApiToken = Environment.GetEnvironmentVariable("SePay__ApiToken") ??
    (File.Exists(tokenPath) ? (await File.ReadAllTextAsync(tokenPath)).Trim() : "");
if (string.IsNullOrWhiteSpace(settings.ApiToken))
{
    Console.Error.WriteLine("Save your SePay LIVE API Token in .local/sepay-api-token.txt. Do not use WebhookApiKey.");
    return 1;
}
var connectionString = Environment.GetEnvironmentVariable("ConnectionStrings__DefaultConnection") ??
    "Server=localhost;Database=fashionai_db;Integrated Security=True;Encrypt=True;TrustServerCertificate=True;";
var connection = new SqlConnectionStringBuilder(connectionString);
if (connection.InitialCatalog != "fashionai_db" ||
    !new[] { "localhost", "lpc:localhost", "localhost,1433", "127.0.0.1,1433" }.Contains(connection.DataSource, StringComparer.OrdinalIgnoreCase))
{
    Console.Error.WriteLine("This operator tool only supports the local development fashionai_db.");
    return 1;
}
await using var db = new AppDbContext(new DbContextOptionsBuilder<AppDbContext>().UseSqlServer(connectionString).Options);
var order = await db.PaymentOrders.AsNoTracking().SingleOrDefaultAsync(x => x.Code == args[0]);
if (order is null) { Console.Error.WriteLine("Order not found. No payment was changed."); return 1; }
using var http = new HttpClient(new HttpClientHandler { AllowAutoRedirect = false }) { Timeout = TimeSpan.FromSeconds(15) };
var options = Options.Create(settings);
var payments = new SePayPaymentService(db, new VipService(db), options);
var reconciliation = new PaymentReconciliationService(db, payments, new SePayTransactionReader(http, options), options);
try
{
    var result = await reconciliation.ReconcileAsync(order.UserId, order.Id, transactionId, default);
    Console.WriteLine($"Verified by SePay API: {result.Code}, {result.Status}, {result.Credits} AI credits. Repeating this command will not grant credits twice.");
    return 0;
}
catch (PaymentException error) { Console.Error.WriteLine($"Reconciliation stopped ({error.StatusCode}): {error.Message}"); return 1; }
