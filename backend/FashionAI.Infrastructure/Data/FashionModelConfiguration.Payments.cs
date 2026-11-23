using FashionAI.Core.Entities;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Data;

internal static partial class FashionModelConfiguration
{
    private static void ConfigurePayments(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<PaymentOrder>(entity =>
        {
            entity.ToTable("payment_orders", table =>
                table.HasCheckConstraint("CK_payment_orders_values", "[amount] > 0 AND [credits] >= 0 AND [duration_days] > 0"));
            entity.HasKey(x => x.Id);
            entity.Property(x => x.Code).HasMaxLength(40).IsRequired();
            entity.HasIndex(x => x.Code).IsUnique();
            entity.Property(x => x.PackageCode).HasMaxLength(30).IsRequired();
            entity.Property(x => x.PlanName).HasMaxLength(100).IsRequired();
            entity.Property(x => x.Amount).HasPrecision(18, 2);
            entity.Property(x => x.Status).HasMaxLength(20).IsRequired();
            entity.Property(x => x.Mode).HasMaxLength(10).IsRequired();
            entity.Property(x => x.BankCode).HasMaxLength(100).IsRequired();
            entity.Property(x => x.AccountNumber).HasMaxLength(100).IsRequired();
            entity.Property(x => x.AccountName).HasMaxLength(200).IsRequired();
            entity.HasIndex(x => new { x.UserId, x.CreatedAt });
            entity.HasIndex(x => x.CreditTransactionId).IsUnique().HasFilter("[credit_transaction_id] IS NOT NULL");
            entity.HasOne(x => x.User).WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Plan).WithMany().HasForeignKey(x => x.PlanId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.CreditTransaction).WithMany().HasForeignKey(x => x.CreditTransactionId).OnDelete(DeleteBehavior.NoAction);
        });
        modelBuilder.Entity<SePayTransaction>(entity =>
        {
            entity.ToTable("sepay_transactions");
            entity.HasKey(x => new { x.Mode, x.Id });
            entity.Property(x => x.Id).ValueGeneratedNever();
            entity.Property(x => x.Mode).HasMaxLength(10);
            entity.Property(x => x.Amount).HasPrecision(18, 2);
            entity.Property(x => x.Outcome).HasMaxLength(50).IsRequired();
            entity.HasIndex(x => x.OrderId);
            entity.HasOne(x => x.Order).WithMany().HasForeignKey(x => x.OrderId).OnDelete(DeleteBehavior.NoAction);
        });
    }
}
