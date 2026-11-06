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
            entity.Property(x => x.PasswordHash).HasMaxLength(512);
            entity.Property(x => x.Status).HasMaxLength(32);
            entity.Property(x => x.Status).HasDefaultValue("active");
            entity.Property(x => x.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => x.Email).IsUnique();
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
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => x.UserId).IsUnique();
        });

        modelBuilder.Entity<FashionProfile>(entity =>
        {
            entity.ToTable("fashion_profiles", table =>
            {
                table.HasCheckConstraint("CK_fashion_profiles_budget", "[budget_min] >= 0 AND [budget_max] >= [budget_min]");
            });
            entity.HasOne(x => x.User).WithOne().HasForeignKey<FashionProfile>(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.BodyShape).HasMaxLength(50);
            entity.Property(x => x.BudgetMin).HasPrecision(18, 2);
            entity.Property(x => x.BudgetMax).HasPrecision(18, 2);
            entity.Property(x => x.Occasion).HasMaxLength(120);
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => x.UserId).IsUnique();
        });

        modelBuilder.Entity<FashionProfileStyle>(entity =>
        {
            entity.ToTable("fashion_profile_styles", table =>
            {
            });
            entity.HasOne(x => x.FashionProfile).WithMany().HasForeignKey(x => x.FashionProfileId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Style).WithMany().HasForeignKey(x => x.StyleId).OnDelete(DeleteBehavior.NoAction);
            entity.HasKey(x => new { x.FashionProfileId, x.StyleId });
        });

        modelBuilder.Entity<Style>(entity =>
        {
            entity.ToTable("styles", table =>
            {
            });
            entity.Property(x => x.Name).HasMaxLength(100);
            entity.Property(x => x.Description).HasMaxLength(2000);
            entity.Property(x => x.IsActive).HasDefaultValue(true);
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => x.Name).IsUnique();
        });

    }
}
