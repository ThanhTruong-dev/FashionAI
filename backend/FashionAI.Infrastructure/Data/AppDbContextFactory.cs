using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace FashionAI.Infrastructure.Data;

public class AppDbContextFactory : IDesignTimeDbContextFactory<AppDbContext>
{
    public AppDbContext CreateDbContext(string[] args)
    {
        var optionsBuilder = new DbContextOptionsBuilder<AppDbContext>();

        // Chuỗi kết nối tạm thời cho EF Tools chạy Migration
        var connectionString = "Server=localhost,1433;Database=fashionai_db;User Id=sa;Password=FashionAI_Local_Dev_Only_ChangeMe!2026;Encrypt=True;TrustServerCertificate=True;Connect Timeout=60;";
        optionsBuilder.UseSqlServer(connectionString);

        return new AppDbContext(optionsBuilder.Options);
    }
}