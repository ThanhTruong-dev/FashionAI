using FashionAI.Core.Entities;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Data;

public class AppDbContext(DbContextOptions<AppDbContext> options) : DbContext(options)
{
    public DbSet<User> Users => Set<User>();

public DbSet<FashionProfile> FashionProfiles => Set<FashionProfile>();
public DbSet<Category> Categories => Set<Category>(); // Thêm DbSet cho danh mục
public DbSet<Product> Products => Set<Product>();
public DbSet<Post> Posts => Set<Post>();
public DbSet<PostTag> PostTags => Set<PostTag>();
public DbSet<ClickLog> ClickLogs => Set<ClickLog>();
public DbSet<Campaign> Campaigns => Set<Campaign>();

protected override void OnModelCreating(ModelBuilder modelBuilder)
{
    base.OnModelCreating(modelBuilder);

    modelBuilder.Entity<User>(entity =>
    {
        entity.ToTable("Users");
        entity.HasKey(user => user.Id);
        entity.Property(user => user.FullName).HasMaxLength(150).IsRequired();
        entity.Property(user => user.Username).HasMaxLength(100).IsRequired();
        entity.Property(user => user.Email).HasMaxLength(254).IsRequired();
        entity.Property(user => user.PasswordHash).HasMaxLength(512).IsRequired();
        entity.Property(user => user.Role).HasMaxLength(32).HasDefaultValue("Shopper").IsRequired();
        entity.Property(user => user.IsMerchantVerified).HasDefaultValue(false);
        entity.Property(user => user.CreatedAt).HasColumnType("datetime2").HasDefaultValueSql("SYSUTCDATETIME()");
        entity.HasIndex(user => user.Username).IsUnique();
        entity.HasIndex(user => user.Email).IsUnique();
    });

    modelBuilder.Entity<FashionProfile>(entity =>
    {
        entity.ToTable("FashionProfiles");
        entity.HasKey(profile => profile.Id);
        entity.Property(profile => profile.PreferredStyles).HasMaxLength(500).IsRequired();
        entity.Property(profile => profile.BudgetFrom).HasPrecision(18, 2);
        entity.Property(profile => profile.BudgetTo).HasPrecision(18, 2);
        entity.Property(profile => profile.PrimaryOccasion).HasMaxLength(120).IsRequired();
        entity.HasIndex(profile => profile.UserId).IsUnique();
        entity.HasOne(profile => profile.User).WithOne(user => user.FashionProfile)
            .HasForeignKey<FashionProfile>(profile => profile.UserId)
            .OnDelete(DeleteBehavior.Cascade);
    });

    // Thêm cấu hình cho bảng Categories (Danh mục)
    modelBuilder.Entity<Category>(entity =>
    {
        entity.ToTable("Categories");
        entity.HasKey(c => c.Id);
        entity.Property(c => c.Name).HasMaxLength(150).IsRequired();
        entity.Property(c => c.Slug).HasMaxLength(150).IsRequired();
        entity.Property(c => c.IsActive).HasDefaultValue(true);
        entity.Property(c => c.CreatedAt).HasColumnType("datetime2").HasDefaultValueSql("SYSUTCDATETIME()");
        entity.HasIndex(c => c.Slug).IsUnique();

        // Quan hệ danh mục cha - con (Self-referencing)
        entity.HasOne(c => c.ParentCategory)
            .WithMany(c => c.SubCategories)
            .HasForeignKey(c => c.ParentCategoryId)
            .OnDelete(DeleteBehavior.Restrict);
    });

    modelBuilder.Entity<Product>(entity =>
    {
        entity.ToTable("Products");
        entity.HasKey(product => product.Id);
        entity.Property(product => product.Name).HasMaxLength(200).IsRequired();
        entity.Property(product => product.Price).HasPrecision(18, 2);
        entity.Property(product => product.ImageUrl).HasMaxLength(2048).IsRequired();
        entity.Property(product => product.StoreUrl).HasMaxLength(2048).IsRequired();
        entity.Property(product => product.StyleTag).HasMaxLength(120).IsRequired();
        entity.Property(product => product.IsPublished).HasDefaultValue(true);
        entity.Property(product => product.IsBoosted).HasDefaultValue(false);
        entity.Property(product => product.CreatedAt).HasColumnType("datetime2").HasDefaultValueSql("SYSUTCDATETIME()");

        entity.HasIndex(product => product.MerchantId);
        entity.HasIndex(product => product.CategoryId); // Thêm index cho CategoryId
        entity.HasIndex(product => product.IsPublished);

        // Liên kết Product với Merchant (User)
        entity.HasOne(product => product.Merchant).WithMany(user => user.Products)
            .HasForeignKey(product => product.MerchantId)
            .OnDelete(DeleteBehavior.Restrict);

        // Liên kết Product với Category (Danh mục sản phẩm)
        entity.HasIndex(p => p.CategoryId);
        entity.HasOne(p => p.Category)
            .WithMany(c => c.Products)
            .HasForeignKey(p => p.CategoryId)
            .OnDelete(DeleteBehavior.Restrict);
    });

    modelBuilder.Entity<Post>(entity =>
    {
        entity.ToTable("Posts");
        entity.HasKey(post => post.Id);
        entity.Property(post => post.ImageUrl).HasMaxLength(2048).IsRequired();
        entity.Property(post => post.Caption).IsRequired();
        entity.Property(post => post.IsSponsored).HasDefaultValue(false);
        entity.Property(post => post.CreatedAt).HasColumnType("datetime2").HasDefaultValueSql("SYSUTCDATETIME()");
        entity.HasIndex(post => post.AuthorId);
        entity.HasOne(post => post.Author).WithMany(user => user.Posts)
            .HasForeignKey(post => post.AuthorId)
            .OnDelete(DeleteBehavior.Restrict);
    });

    modelBuilder.Entity<PostTag>(entity =>
    {
        entity.ToTable("PostTags");
        entity.HasKey(tag => tag.Id);
        entity.HasIndex(tag => tag.PostId);
        entity.HasIndex(tag => tag.ProductId);
        entity.HasOne(tag => tag.Post).WithMany(post => post.Tags)
            .HasForeignKey(tag => tag.PostId)
            .OnDelete(DeleteBehavior.Cascade);
        entity.HasOne(tag => tag.Product).WithMany()
            .HasForeignKey(tag => tag.ProductId)
            .OnDelete(DeleteBehavior.Restrict);
    });

    modelBuilder.Entity<ClickLog>(entity =>
    {
        entity.ToTable("ClickLogs");
        entity.HasKey(log => log.Id);
        entity.Property(log => log.IpAddress).HasMaxLength(45).IsRequired();
        entity.Property(log => log.ClickedAt).HasColumnType("datetime2").HasDefaultValueSql("SYSUTCDATETIME()");
        entity.HasIndex(log => log.ProductId);
        entity.HasIndex(log => log.UserId);
        entity.HasIndex(log => log.ClickedAt);
        entity.HasOne(log => log.Product).WithMany(product => product.ClickLogs)
            .HasForeignKey(log => log.ProductId)
            .OnDelete(DeleteBehavior.Restrict);
        entity.HasOne<User>().WithMany().HasForeignKey(log => log.UserId)
            .OnDelete(DeleteBehavior.SetNull);
    });

    modelBuilder.Entity<Campaign>(entity =>
    {
        entity.ToTable("Campaigns");
        entity.HasKey(campaign => campaign.Id);
        entity.Property(campaign => campaign.Title).HasMaxLength(200).IsRequired();
        entity.Property(campaign => campaign.Budget).HasPrecision(18, 2);
        entity.Property(campaign => campaign.Status).HasMaxLength(32).HasDefaultValue("Running").IsRequired();
        entity.Property(campaign => campaign.StartDate).HasColumnType("datetime2");
        entity.Property(campaign => campaign.EndDate).HasColumnType("datetime2");
        entity.HasIndex(campaign => campaign.MerchantId);
        entity.HasIndex(campaign => campaign.Status);
        entity.HasIndex(campaign => new { campaign.StartDate, campaign.EndDate });
        entity.HasOne(campaign => campaign.Merchant).WithMany()
            .HasForeignKey(campaign => campaign.MerchantId)
            .OnDelete(DeleteBehavior.Restrict);
    });

    modelBuilder.Entity<Category>(entity =>
    {
        entity.ToTable("Categories");
        entity.HasKey(c => c.Id);
        entity.Property(c => c.Name).HasMaxLength(150).IsRequired();
        entity.Property(c => c.Slug).HasMaxLength(150).IsRequired();
        entity.Property(c => c.IsActive).HasDefaultValue(true);
        entity.Property(c => c.CreatedAt).HasColumnType("datetime2").HasDefaultValueSql("SYSUTCDATETIME()");
        entity.HasIndex(c => c.Slug).IsUnique();

        // Quan hệ danh mục cha - con
        entity.HasOne(c => c.ParentCategory)
            .WithMany(c => c.SubCategories)
            .HasForeignKey(c => c.ParentCategoryId)
            .OnDelete(DeleteBehavior.Restrict);
    });
}
}