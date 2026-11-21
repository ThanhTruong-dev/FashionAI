using FashionAI.Core.Entities;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Data;

internal static partial class FashionModelConfiguration
{
    private static void ConfigureRecommendation(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<AiAnalysisRequest>(entity =>
        {
            entity.ToTable("ai_analysis_requests", table =>
            {
            });
            entity.HasOne(x => x.User).WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.ImagePath).HasMaxLength(2048);
            entity.Property(x => x.Status).HasMaxLength(32);
            entity.Property(x => x.Status).HasDefaultValue("pending");
            entity.Property(x => x.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => new { x.UserId, x.CreatedAt });
            entity.HasIndex(x => x.Status);
        });

        modelBuilder.Entity<AiRecommendationRun>(entity =>
        {
            entity.ToTable("ai_recommendation_runs", table =>
            {
                table.HasCheckConstraint("CK_ai_recommendation_runs_preferences_json", "ISJSON([preferences_json]) = 1");
            });
            entity.HasOne(x => x.Request).WithMany().HasForeignKey(x => x.RequestId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.ModelVersion).HasMaxLength(150);
            entity.Property(x => x.PreferencesJson).HasColumnType("nvarchar(max)");
            entity.Property(x => x.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => new { x.RequestId, x.CreatedAt });
        });

        modelBuilder.Entity<AiRecommendationItem>(entity =>
        {
            entity.ToTable("ai_recommendation_items", table =>
            {
                table.HasCheckConstraint("CK_ai_recommendation_items_product_target", "([product_id] IS NOT NULL AND [external_product_id] IS NULL AND [external_product_code] IS NULL) OR ([product_id] IS NULL AND [external_product_id] IS NOT NULL) OR ([product_id] IS NULL AND [external_product_id] IS NULL AND [external_product_code] IS NOT NULL AND [product_snapshot_json] IS NOT NULL)");
                table.HasCheckConstraint("CK_ai_recommendation_items_snapshot", "[product_snapshot_json] IS NULL OR ISJSON([product_snapshot_json]) = 1");
                table.HasCheckConstraint("CK_ai_recommendation_items_rank", "[rank] > 0");
            });
            entity.HasOne(x => x.Run).WithMany().HasForeignKey(x => x.RunId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Product).WithMany().HasForeignKey(x => x.ProductId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.ExternalProduct).WithMany().HasForeignKey(x => x.ExternalProductId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.ExternalProductCode).HasMaxLength(200);
            entity.Property(x => x.Score).HasPrecision(18, 8);
            entity.Property(x => x.Reason).HasMaxLength(2000);
            entity.Property(x => x.ProductSnapshotJson).HasColumnType("nvarchar(max)");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => new { x.RunId, x.Rank }).IsUnique();
            entity.HasIndex(x => new { x.RunId, x.ProductId }).IsUnique();
            entity.HasIndex(x => new { x.RunId, x.ExternalProductId }).IsUnique();
            entity.HasAlternateKey(x => new { x.Id, x.RunId });
        });

        modelBuilder.Entity<AiFeedback>(entity =>
        {
            entity.ToTable("ai_feedback", table =>
            {
                table.HasCheckConstraint("CK_ai_feedback_rating", "[rating] BETWEEN 1 AND 5");
            });
            entity.HasOne(x => x.User).WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Run).WithMany().HasForeignKey(x => x.RunId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.Comment).HasMaxLength(2000);
            entity.Property(x => x.IsLiked);
            entity.Property(x => x.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.Property(x => x.UpdatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => new { x.RunId, x.UserId });
            entity.HasIndex(x => new { x.UserId, x.RunId, x.ItemId }).IsUnique().HasFilter(null);
            entity.HasOne(x => x.Item).WithMany().HasForeignKey(x => new { x.ItemId, x.RunId })
                .HasPrincipalKey(x => new { x.Id, x.RunId }).OnDelete(DeleteBehavior.NoAction);
        });

        modelBuilder.Entity<ProductTrendAnalysis>(entity =>
        {
            entity.ToTable("product_trend_analyses", table =>
            {
                table.HasCheckConstraint("CK_product_trend_analyses_percentages", "[positive_percentage] BETWEEN 0 AND 100 AND [negative_percentage] BETWEEN 0 AND 100 AND [hotness_score] BETWEEN 0 AND 100");
            });
            entity.HasKey(x => x.ProductId);
            entity.HasOne(x => x.Product).WithOne().HasForeignKey<ProductTrendAnalysis>(x => x.ProductId).OnDelete(DeleteBehavior.Cascade);
            entity.Property(x => x.SentimentStatus).HasMaxLength(32).HasDefaultValue("Neutral").IsRequired();
            entity.Property(x => x.PositivePercentage).HasPrecision(5, 2);
            entity.Property(x => x.NegativePercentage).HasPrecision(5, 2);
            entity.Property(x => x.HotnessScore).HasPrecision(5, 2);
            entity.Property(x => x.SentimentModifier).HasPrecision(5, 2).HasDefaultValue(0m);
            entity.Property(x => x.ActionRecommendation).HasMaxLength(500).IsRequired();
            entity.Property(x => x.LastAnalyzedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasIndex(x => new { x.SentimentStatus, x.HotnessScore });
        });

        modelBuilder.Entity<SavedOutfit>(entity =>
        {
            entity.ToTable("saved_outfits", table =>
            {
                table.HasCheckConstraint("CK_saved_outfits_items_snapshot_json", "ISJSON([items_snapshot_json]) = 1");
            });
            entity.HasOne(x => x.User).WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Run).WithMany().HasForeignKey(x => x.RunId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.ItemsSnapshotJson).HasColumnType("nvarchar(max)");
            entity.Property(x => x.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => new { x.UserId, x.CreatedAt });
        });

        modelBuilder.Entity<AiRecommendationEvent>(entity =>
        {
            entity.ToTable("ai_recommendation_events", table =>
            {
                table.HasCheckConstraint("CK_ai_recommendation_events_type", "[event_type] IN ('impression','click','save','dismiss','purchase')");
                table.HasCheckConstraint("CK_ai_recommendation_events_item", "[event_type] = 'impression' OR [item_id] IS NOT NULL");
                table.HasCheckConstraint("CK_ai_recommendation_events_metadata_json", "ISJSON([metadata_json]) = 1");
            });
            entity.HasOne(x => x.Run).WithMany().HasForeignKey(x => x.RunId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.User).WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.EventType).HasMaxLength(32);
            entity.Property(x => x.SessionId).HasMaxLength(100);
            entity.Property(x => x.MetadataJson).HasColumnType("nvarchar(max)");
            entity.Property(x => x.OccurredAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => new { x.RunId, x.OccurredAt });
            entity.HasIndex(x => new { x.ItemId, x.EventType, x.OccurredAt });
            entity.HasIndex(x => new { x.UserId, x.OccurredAt });
            entity.HasOne(x => x.Item).WithMany().HasForeignKey(x => new { x.ItemId, x.RunId })
                .HasPrincipalKey(x => new { x.Id, x.RunId }).OnDelete(DeleteBehavior.NoAction);
        });

    }
}
