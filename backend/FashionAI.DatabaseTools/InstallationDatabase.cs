using FashionAI.Infrastructure.Data;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace FashionAI.DatabaseTools;

// Separate from the legacy repair tool: never drops tables or resets a database.
internal static class InstallationDatabase
{
    public static async Task RunAsync(string command)
    {
        var audit = command == "migration-audit";
        var test = command == "installation-test";
        var cs = new SqlConnectionStringBuilder(audit
            ? "Server=localhost;Database=fashionai_offline;Integrated Security=True;TrustServerCertificate=True"
            : Environment.GetEnvironmentVariable("ConnectionStrings__DefaultConnection"));
        if (!audit)
        {
            var environments = new[] { Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT"),
                Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") };
            if (!environments.Contains("Development") || environments.Any(e => !string.IsNullOrEmpty(e) && e != "Development"))
                throw new InvalidOperationException("Installation requires Development.");
            var allowed = test
                ? Regex.IsMatch(cs.InitialCatalog, "^fashionai_install_test_[a-zA-Z0-9_]+$") &&
                    new[] { @"lpc:.\SQLEXPRESS", @".\SQLEXPRESS" }.Contains(cs.DataSource) && cs.IntegratedSecurity
                : cs.InitialCatalog == "fashionai_db" && cs.DataSource == "onboarding-sql,1433" &&
                    Environment.GetEnvironmentVariable("FASHIONAI_BOOTSTRAP_NEW") == "1";
            if (!allowed) throw new InvalidOperationException("Refusing installation outside the dedicated onboarding server or named local test database.");
        }
        await using var db = new AppDbContext(new DbContextOptionsBuilder<AppDbContext>().UseSqlServer(cs.ConnectionString).Options);
        var model = SchemaVerification.VerifyModel(db);
        var migrations = db.Database.GetMigrations().ToArray();
        var drift = db.Database.HasPendingModelChanges();
        Console.WriteLine(JsonSerializer.Serialize(new { Model = model, Migrations = migrations, PendingModelChanges = drift }));
        if (drift) throw new InvalidOperationException("Model differs from the migration snapshot. Ask the migration owner; do not generate a migration automatically.");
        if (audit)
        {
            // Generate SQL in memory only; no connection and no execution.
            var sql = db.GetService<IMigrator>().GenerateScript();
            Console.WriteLine($"PASS: offline SQL generated ({sql.Length} characters); no database connection opened.");
            return;
        }

        var masterCs = new SqlConnectionStringBuilder(cs.ConnectionString) { InitialCatalog = "master" };
        await using var master = new SqlConnection(masterCs.ConnectionString);
        await master.OpenAsync();
        await using var check = master.CreateCommand();
        check.CommandText = "SELECT DB_ID(@name)";
        check.Parameters.AddWithValue("@name", cs.InitialCatalog);
        var exists = await check.ExecuteScalarAsync() is not DBNull;
        if (exists)
        {
            // Repeated startup may verify a fully installed database, never upgrade one.
            if (test || !(await db.Database.GetAppliedMigrationsAsync()).SequenceEqual(migrations))
                throw new InvalidOperationException("Target already exists and is not a completed onboarding installation. No migration/reset was performed.");
        }
        else
        {
            await db.Database.MigrateAsync();
        }
        await SchemaVerification.VerifyDatabaseAsync(db);
        Console.WriteLine($"PASS: {cs.InitialCatalog}: {migrations.Length} migrations, schema verified, no pending migrations. Test databases are retained.");
    }
}
