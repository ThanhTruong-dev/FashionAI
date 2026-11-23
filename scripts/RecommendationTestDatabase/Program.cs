using FashionAI.Infrastructure.Data;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using System.Text.RegularExpressions;
using System.Text.Json;

// Test-only entry point. Never accepts the main database or its published port.
var cs = new SqlConnectionStringBuilder(Environment.GetEnvironmentVariable("ConnectionStrings__DefaultConnection"));
if (Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT") != "Development" ||
    cs.DataSource != "127.0.0.1,11433" || !Regex.IsMatch(cs.InitialCatalog, "^fashionai_contract_test_[a-f0-9]+$"))
    throw new InvalidOperationException("Only a named contract test DB on the onboarding SQL port is allowed.");
var masterCs = new SqlConnectionStringBuilder(cs.ConnectionString) { InitialCatalog = "master" };
await using var master = new SqlConnection(masterCs.ConnectionString);
await master.OpenAsync();
await using var check = master.CreateCommand();
check.CommandText = "SELECT DB_ID(@name)";
check.Parameters.AddWithValue("@name", cs.InitialCatalog);
if (await check.ExecuteScalarAsync() is not DBNull)
    throw new InvalidOperationException("Target exists; refusing any reset or reinitialization.");
await using var db = new AppDbContext(new DbContextOptionsBuilder<AppDbContext>().UseSqlServer(cs.ConnectionString).Options);
await db.Database.MigrateAsync();
Console.WriteLine(JsonSerializer.Serialize(new { Database = cs.InitialCatalog,
    AppliedMigrations = (await db.Database.GetAppliedMigrationsAsync()).Count(),
    Products = await db.Products.CountAsync(), ExternalProducts = await db.ExternalProducts.CountAsync() }));
