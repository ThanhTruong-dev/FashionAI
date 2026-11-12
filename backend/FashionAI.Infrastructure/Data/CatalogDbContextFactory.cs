using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace FashionAI.Infrastructure.Data;

public class CatalogDbContextFactory : IDesignTimeDbContextFactory<CatalogDbContext>
{
    public CatalogDbContext CreateDbContext(string[] args)
    {
        if (Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT") != "Development")
            throw new InvalidOperationException("Catalog migrations require DOTNET_ENVIRONMENT=Development.");
        var connection = new SqlConnectionStringBuilder(Environment.GetEnvironmentVariable("ConnectionStrings__DefaultConnection")
            ?? throw new InvalidOperationException("ConnectionStrings__DefaultConnection is required."));
        if (connection.InitialCatalog != "EcommerceSellerStudio" ||
            !new[] { "localhost", "localhost,1433", "127.0.0.1", "127.0.0.1,1433" }.Contains(connection.DataSource, StringComparer.OrdinalIgnoreCase))
            throw new InvalidOperationException("Catalog migrations are restricted to local EcommerceSellerStudio.");
        return new CatalogDbContext(new DbContextOptionsBuilder<CatalogDbContext>()
            .UseSqlServer(connection.ConnectionString, sql => sql.MigrationsHistoryTable("__CatalogMigrationsHistory")).Options);
    }
}
