using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;
using Microsoft.Data.SqlClient;

namespace FashionAI.Infrastructure.Data;

public class AppDbContextFactory : IDesignTimeDbContextFactory<AppDbContext>
{
    public AppDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<AppDbContext>();

        var environments = new[] { Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT"),
            Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") };
        if (!environments.Any(x => string.Equals(x, "Development", StringComparison.OrdinalIgnoreCase)) ||
            environments.Any(x => !string.IsNullOrWhiteSpace(x) && !string.Equals(x, "Development", StringComparison.OrdinalIgnoreCase)))
        {
            throw new InvalidOperationException("EF design-time commands require DOTNET_ENVIRONMENT=Development.");
        }

        var connectionString = Environment.GetEnvironmentVariable("ConnectionStrings__DefaultConnection");
        if (string.IsNullOrWhiteSpace(connectionString))
        {
            throw new InvalidOperationException("Set ConnectionStrings__DefaultConnection explicitly; no credentials are stored in source.");
        }
        var connection = new SqlConnectionStringBuilder(connectionString);
        var isLocalTest = connection.InitialCatalog.StartsWith("fashionai_test_", StringComparison.OrdinalIgnoreCase) &&
            new[] { @"lpc:.\SQLEXPRESS", @".\SQLEXPRESS", "localhost,1433", "127.0.0.1,1433" }.Contains(connection.DataSource, StringComparer.OrdinalIgnoreCase);
        var isAllowedDatabase = string.Equals(connection.InitialCatalog, "fashionai_db", StringComparison.OrdinalIgnoreCase) ||
            connection.InitialCatalog.StartsWith("fashionai_migration_", StringComparison.OrdinalIgnoreCase);
        if (!isLocalTest && (!isAllowedDatabase ||
            !new[] { "localhost", "lpc:localhost", "localhost,1433", "127.0.0.1,1433", "sqlserver,1433" }.Contains(connection.DataSource, StringComparer.OrdinalIgnoreCase)))
        {
            throw new InvalidOperationException("EF design-time commands are restricted to the configured local FashionAI development database.");
        }
        optionsBuilder.UseSqlServer(connectionString);

        return new AppDbContext(optionsBuilder.Options);
    }
}
