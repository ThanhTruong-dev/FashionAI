using FashionAI.Core.Entities;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Data;

internal static partial class FashionModelConfiguration
{
    private static void ConfigureAccount(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<User>(entity =>
        {
            entity.ToTable("users", table =>
            {
            });
            entity.Property(x => x.Email).HasMaxLength(254);
            entity.Property(x => x.GoogleSubject).HasMaxLength(255);
            entity.Property(x => x.FacebookSubject).HasMaxLength(255);
            entity.Property(x => x.PasswordHash).HasMaxLength(512);
            entity.Property(x => x.PublicId).HasDefaultValueSql("NEWID()");
            entity.Property(x => x.Username).HasMaxLength(50).IsRequired();
            entity.Property(x => x.Status).HasMaxLength(32);
            entity.Property(x => x.Status).HasDefaultValue("active");
            entity.Property(x => x.IsEmailVerified).HasDefaultValue(false);
            entity.Property(x => x.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => x.Email).IsUnique();
            entity.HasIndex(x => x.GoogleSubject).IsUnique().HasFilter("[google_subject] IS NOT NULL");
            entity.HasIndex(x => x.FacebookSubject).IsUnique().HasFilter("[facebook_subject] IS NOT NULL");
            entity.HasIndex(x => x.PublicId).IsUnique();
            entity.HasIndex(x => x.Username).IsUnique();
        });

        modelBuilder.Entity<Role>(entity =>
        {
            entity.ToTable("roles", table =>
            {
            });
            entity.Property(x => x.Code).HasMaxLength(50);
            entity.Property(x => x.Name).HasMaxLength(100);
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => x.Code).IsUnique();
            entity.HasData(
                new Role { Id = 1, Code = "Shopper", Name = "Shopper" },
                new Role { Id = 2, Code = "Merchant", Name = "Merchant" },
                new Role { Id = 3, Code = "Admin", Name = "Admin" });
        });

        modelBuilder.Entity<UserRole>(entity =>
        {
            entity.ToTable("user_roles", table =>
            {
            });
            entity.HasOne(x => x.User).WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Role).WithMany().HasForeignKey(x => x.RoleId).OnDelete(DeleteBehavior.NoAction);
            entity.HasKey(x => new { x.UserId, x.RoleId });
        });

        modelBuilder.Entity<PasswordResetToken>(entity =>
        {
            entity.ToTable("password_reset_tokens", table =>
            {
            });
            entity.HasOne(x => x.User).WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.TokenHash).HasMaxLength(128);
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => x.TokenHash).IsUnique();
            entity.HasIndex(x => new { x.UserId, x.ExpiresAt });
        });

        modelBuilder.Entity<UserProfile>(entity =>
        {
            entity.ToTable("user_profiles", table =>
            {
            });
            entity.HasOne(x => x.User).WithOne().HasForeignKey<UserProfile>(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.DisplayName).HasMaxLength(150);
            entity.Property(x => x.AvatarUrl).HasMaxLength(2048);
            entity.Property(x => x.Bio).HasMaxLength(2000);
            entity.Property(x => x.IsProfilePublic).HasDefaultValue(true);
            entity.Property(x => x.ReceiveWeeklyStyleEmails).HasDefaultValue(false);
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => x.UserId).IsUnique();
        });

        modelBuilder.Entity<UserSession>(entity =>
        {
            entity.ToTable("user_sessions");
            entity.HasKey(x => x.SessionId);
            entity.HasOne(x => x.User).WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.DeviceName).HasMaxLength(120).IsRequired();
            entity.Property(x => x.Browser).HasMaxLength(120).IsRequired();
            entity.Property(x => x.OperatingSystem).HasMaxLength(120).IsRequired();
            entity.Property(x => x.Location).HasMaxLength(160).IsRequired();
            entity.Property(x => x.IpAddress).HasMaxLength(45).IsRequired();
            entity.HasIndex(x => new { x.UserId, x.RevokedAt, x.ExpiresAt });
        });

        modelBuilder.Entity<DataExportRequest>(entity =>
        {
            entity.ToTable("data_export_requests");
            entity.HasKey(x => x.RequestId);
            entity.Property(x => x.Status).HasMaxLength(32).HasDefaultValue("requested").IsRequired();
            entity.Property(x => x.DownloadUrl).HasMaxLength(2048);
            entity.HasOne<User>().WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.HasIndex(x => new { x.UserId, x.RequestedAt });
        });

        modelBuilder.Entity<AccountDeletionRequest>(entity =>
        {
            entity.ToTable("account_deletion_requests");
            entity.HasKey(x => x.RequestId);
            entity.Property(x => x.Status).HasMaxLength(32).HasDefaultValue("requested").IsRequired();
            entity.HasOne<User>().WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.HasIndex(x => new { x.UserId, x.Status });
        });

        modelBuilder.Entity<FashionProfile>(entity =>
        {
            entity.ToTable("fashion_profiles", table =>
            {
                table.HasCheckConstraint("CK_fashion_profiles_budget", "[budget_min] >= 0 AND [budget_max] >= [budget_min]");
                table.HasCheckConstraint("CK_fashion_profiles_measurements", "([height] = 0 OR [height] BETWEEN 50 AND 250) AND ([weight] = 0 OR [weight] BETWEEN 10 AND 500)");
            });
            entity.HasOne(x => x.User).WithOne().HasForeignKey<FashionProfile>(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.BodyShape).HasMaxLength(50);
            entity.Property(x => x.BudgetMin).HasPrecision(18, 2);
            entity.Property(x => x.BudgetMax).HasPrecision(18, 2);
            entity.Property(x => x.Height).HasPrecision(5, 2).HasDefaultValue(0m);
            entity.Property(x => x.Weight).HasPrecision(5, 2).HasDefaultValue(0m);
            entity.Property(x => x.Occasion).HasMaxLength(120);
            entity.Property(x => x.LastUpdatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => x.UserId).IsUnique();
        });

        modelBuilder.Entity<FashionProfileStyle>(entity =>
        {
            entity.ToTable("fashion_profile_styles", table =>
            {
            });
            entity.HasOne(x => x.FashionProfile).WithMany(x => x.Styles).HasForeignKey(x => x.FashionProfileId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Style).WithMany().HasForeignKey(x => x.StyleId).OnDelete(DeleteBehavior.NoAction);
            entity.HasKey(x => new { x.FashionProfileId, x.StyleId });
        });

        modelBuilder.Entity<Style>(entity =>
        {
            entity.ToTable("styles", table =>
            {
            });
            entity.Property(x => x.Name).HasMaxLength(100);
            entity.Property(x => x.Code).HasMaxLength(100).IsRequired();
            entity.Property(x => x.Description).HasMaxLength(2000);
            entity.Property(x => x.IsActive).HasDefaultValue(true);
            entity.Property(x => x.DisplayOrder).HasDefaultValue(0);
            entity.Property(x => x.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.Property(x => x.UpdatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => x.Name).IsUnique();
            entity.HasIndex(x => x.Code).IsUnique();
            entity.HasData(
                new Style { Id = 1, Name = "Minimalist", Code = "minimalist", DisplayOrder = 1, IsActive = true, CreatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc), UpdatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc) },
                new Style { Id = 2, Name = "Smart Casual", Code = "smart-casual", DisplayOrder = 2, IsActive = true, CreatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc), UpdatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc) },
                new Style { Id = 3, Name = "Streetwear", Code = "streetwear", DisplayOrder = 3, IsActive = true, CreatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc), UpdatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc) },
                new Style { Id = 4, Name = "Vintage", Code = "vintage", DisplayOrder = 4, IsActive = true, CreatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc), UpdatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc) },
                new Style { Id = 5, Name = "Feminine", Code = "feminine", DisplayOrder = 5, IsActive = true, CreatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc), UpdatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc) },
                new Style { Id = 6, Name = "Sporty", Code = "sporty", DisplayOrder = 6, IsActive = true, CreatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc), UpdatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc) },
                new Style { Id = 7, Name = "Classic", Code = "classic", DisplayOrder = 7, IsActive = true, CreatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc), UpdatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc) });
        });

        modelBuilder.Entity<Occasion>(entity =>
        {
            entity.ToTable("occasions");
            entity.HasKey(x => x.Id);
            entity.Property(x => x.DisplayName).HasMaxLength(150).IsRequired();
            entity.Property(x => x.Code).HasMaxLength(24).IsRequired();
            entity.Property(x => x.Description).HasMaxLength(2000);
            entity.Property(x => x.DisplayOrder).HasDefaultValue(0);
            entity.Property(x => x.IsActive).HasDefaultValue(true);
            entity.Property(x => x.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.Property(x => x.UpdatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasIndex(x => x.Code).IsUnique();
            entity.HasData(
                new Occasion { Id = 1, DisplayName = "Đi làm", Code = "work", DisplayOrder = 1, IsActive = true, CreatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc), UpdatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc) },
                new Occasion { Id = 2, DisplayName = "Đi chơi", Code = "casual", DisplayOrder = 2, IsActive = true, CreatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc), UpdatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc) },
                new Occasion { Id = 3, DisplayName = "Sự kiện", Code = "event", DisplayOrder = 3, IsActive = true, CreatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc), UpdatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc) },
                new Occasion { Id = 4, DisplayName = "Du lịch", Code = "travel", DisplayOrder = 4, IsActive = true, CreatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc), UpdatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc) },
                new Occasion { Id = 5, DisplayName = "Trang trọng", Code = "formal", DisplayOrder = 5, IsActive = true, CreatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc), UpdatedAt = new DateTime(2026, 1, 1, 0, 0, 0, DateTimeKind.Utc) });
        });

    }
}
