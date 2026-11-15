using FashionAI.Core.Entities;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Data;

public class CatalogDbContext(DbContextOptions<CatalogDbContext> options) : DbContext(options)
{
    public DbSet<CatalogProduct> Products => Set<CatalogProduct>();
    public DbSet<CatalogCategory> Categories => Set<CatalogCategory>();
    public DbSet<FashionProductDetails> FashionProductDetails => Set<FashionProductDetails>();
    public DbSet<CatalogLook> CatalogLooks => Set<CatalogLook>();
    public DbSet<CatalogStoreSettings> CatalogStoreSettings => Set<CatalogStoreSettings>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<CatalogLook>(e =>
        {
            e.ToTable("CatalogLooks", "dbo"); e.HasKey(x => x.Id);
            e.Property(x => x.Title).HasMaxLength(150).IsRequired();
            e.Property(x => x.Caption).HasMaxLength(2000).IsRequired();
            e.Property(x => x.AuthorId).HasMaxLength(150).IsRequired();
            e.Property(x => x.ImageUrl).HasColumnType("nvarchar(max)").IsRequired();
            e.Property(x => x.CreatedAt).HasColumnType("datetime2");
            e.HasIndex(x => x.CreatedAt);
        });
        modelBuilder.Entity<CatalogLookPin>(e =>
        {
            e.ToTable("CatalogLookPins", "dbo", t => t.HasCheckConstraint("CK_CatalogLookPins_Position", "[X] >= 0 AND [X] <= 1 AND [Y] >= 0 AND [Y] <= 1"));
            e.HasKey(x => x.Id);
            e.Property(x => x.X).HasPrecision(9, 6); e.Property(x => x.Y).HasPrecision(9, 6);
            e.HasIndex(x => new { x.LookId, x.ProductId }).IsUnique();
            e.HasOne(x => x.Look).WithMany(x => x.Pins).HasForeignKey(x => x.LookId).OnDelete(DeleteBehavior.Cascade);
            e.HasOne(x => x.Product).WithMany().HasForeignKey(x => x.ProductId).OnDelete(DeleteBehavior.Restrict);
        });
        modelBuilder.Entity<CatalogStoreSettings>(e =>
        {
            e.ToTable("CatalogStoreSettings", "dbo"); e.HasKey(x => x.Id);
            e.Property(x => x.StoreName).HasMaxLength(150).IsRequired();
            e.Property(x => x.Revision).IsConcurrencyToken();
            e.HasData(new CatalogStoreSettings());
        });
        modelBuilder.Entity<FashionProductDetails>(e =>
        {
            e.ToTable("FashionProductDetails", "dbo");
            e.HasKey(x => x.ProductId);
            e.Property(x => x.Sku).HasMaxLength(100).IsRequired();
            e.HasIndex(x => x.Sku).IsUnique();
            e.Property(x => x.Style).HasMaxLength(120).IsRequired();
            e.Property(x => x.Marketplace).HasMaxLength(50).IsRequired();
            e.Property(x => x.StoreUrl).HasMaxLength(2048).IsRequired();
            e.Property(x => x.Color).HasMaxLength(20).IsRequired();
            e.Property(x => x.ImageDataUrl).HasColumnType("nvarchar(max)");
            e.Property(x => x.TagsJson).HasColumnType("nvarchar(max)").HasDefaultValue("[]");
            e.HasOne(x => x.Product).WithOne(x => x.FashionDetails)
                .HasForeignKey<FashionProductDetails>(x => x.ProductId).OnDelete(DeleteBehavior.Cascade);
        });
        modelBuilder.Entity<CatalogCategory>(e =>
        {
            e.ToTable("Categories", "dbo");
            e.HasKey(x => x.Id);
            e.Property(x => x.Id).HasColumnName("CategoryId");
            e.Property(x => x.Name).HasColumnName("CategoryName").HasMaxLength(150);
            e.Property(x => x.Slug).HasMaxLength(150);
            e.Property(x => x.CreatedAt).HasColumnType("datetime");
            e.HasIndex(x => x.Slug).IsUnique();
            e.HasOne(x => x.ParentCategory).WithMany(x => x.SubCategories)
                .HasForeignKey(x => x.ParentCategoryId).OnDelete(DeleteBehavior.Restrict);
        });
        modelBuilder.Entity<CatalogProduct>(e =>
        {
            e.ToTable("Products", "dbo");
            e.HasKey(x => x.Id);
            e.Property(x => x.Id).HasColumnName("ProductId");
            e.Property(x => x.Name).HasColumnName("ProductName").HasMaxLength(200);
            e.Property(x => x.Slug).HasMaxLength(200);
            e.Property(x => x.Price).HasPrecision(18, 2);
            e.Property(x => x.ImageUrl).HasMaxLength(500);
            e.Property(x => x.CreatedAt).HasColumnType("datetime");
            e.HasIndex(x => x.Slug).IsUnique();
            e.HasOne(x => x.Category).WithMany(x => x.Products)
                .HasForeignKey(x => x.CategoryId).OnDelete(DeleteBehavior.Restrict);
        });
    }
}
