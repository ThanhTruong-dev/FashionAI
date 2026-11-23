using FashionAI.DatabaseTools;
using FashionAI.Infrastructure.Data;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using System.Text.Json;

var command = args.FirstOrDefault() ?? "inspect";
if (command is "bootstrap-new" or "installation-test" or "migration-audit")
{
    await InstallationDatabase.RunAsync(command);
    return;
}
if (!new[] { "inspect", "migrate", "verify", "model", "test-crud", "create-demo-admin" }.Contains(command))
    throw new ArgumentException("Usage: dotnet run --project FashionAI.DatabaseTools -- [inspect|migrate|verify|model|test-crud|create-demo-admin]");

var connectionString = Environment.GetEnvironmentVariable("ConnectionStrings__DefaultConnection");
if (command == "model")
{
    // Model verification never opens a SQL connection.
    connectionString = "Server=localhost,1433;Database=fashionai_db;Integrated Security=True;TrustServerCertificate=True";
}
else
{
    var environments = new[] { Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT"),
        Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") };
    if (!environments.Any(x => string.Equals(x, "Development", StringComparison.OrdinalIgnoreCase)) ||
        environments.Any(x => !string.IsNullOrWhiteSpace(x) && !string.Equals(x, "Development", StringComparison.OrdinalIgnoreCase)))
        throw new InvalidOperationException("Database tools require DOTNET_ENVIRONMENT=Development.");
    if (string.IsNullOrWhiteSpace(connectionString))
        throw new InvalidOperationException("ConnectionStrings__DefaultConnection is required.");
    var cs = new SqlConnectionStringBuilder(connectionString);
    var isAllowedDatabase = string.Equals(cs.InitialCatalog, "fashionai_db", StringComparison.OrdinalIgnoreCase) ||
        cs.InitialCatalog.StartsWith("fashionai_migration_", StringComparison.OrdinalIgnoreCase);
    if (!isAllowedDatabase ||
        !new[] { "localhost,1433", "127.0.0.1,1433", "sqlserver,1433" }.Contains(cs.DataSource, StringComparer.OrdinalIgnoreCase))
        throw new InvalidOperationException("Only the local development fashionai_db on port 1433 is allowed.");
}

await using var db = new AppDbContext(new DbContextOptionsBuilder<AppDbContext>().UseSqlServer(connectionString).Options);
var modelSummary = SchemaVerification.VerifyModel(db);
Console.WriteLine(JsonSerializer.Serialize(modelSummary, new JsonSerializerOptions { WriteIndented = true }));
if (command == "model") return;

// The server edition and target identity are checked even for inspect/verify.
await DevelopmentDatabase.VerifyServerAsync(connectionString!);
if (command == "create-demo-admin")
{
    await DevelopmentAccounts.CreateDemoAdminAsync(db);
    return;
}
if (command == "test-crud")
{
    await IntegrationTestsRunner.RunAllTestsAsync(db);
    return;
}
if (command == "migrate")
{
    await DevelopmentDatabase.PrepareForMigrationAsync(db);
    await db.Database.MigrateAsync();
}
if (command == "verify" || command == "migrate")
{
    await SchemaVerification.VerifyDatabaseAsync(db);
    await RecommendationChecks.RunAsync(db);
    Console.WriteLine("PASS: database schema matches all specified model tables; relational integration checks rolled back.");
}
else
{
    await DevelopmentDatabase.InspectAsync(db);
}
