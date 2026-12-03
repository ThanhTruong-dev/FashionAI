using FashionAI.Core.Entities;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Data;

internal static partial class FashionModelConfiguration
{
    private static void ConfigureCommerce(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<VipPlan>(entity =>
        {
            entity.ToTable("vip_plans", table =>
            {
                table.HasCheckConstraint("CK_vip_plans_values", "[credits_per_period] >= 0 AND [duration_days] > 0 AND [demo_price] >= 0");
            });
            entity.Property(x => x.Name).HasMaxLength(100);
            entity.Property(x => x.DemoPrice).HasPrecision(18, 2);
            entity.HasKey(x => x.Id);
        });

        modelBuilder.Entity<VipSubscription>(entity =>
        {
            entity.ToTable("vip_subscriptions", table =>
            {
                table.HasCheckConstraint("CK_vip_subscriptions_dates", "[ends_at] > [starts_at]");
            });
            entity.HasOne(x => x.User).WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Plan).WithMany().HasForeignKey(x => x.PlanId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.Status).HasMaxLength(32);
            entity.Property(x => x.Status).HasDefaultValue("active");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => new { x.UserId, x.Status, x.EndsAt });
        });

        modelBuilder.Entity<AiCreditTransaction>(entity =>
        {
            entity.ToTable("ai_credit_transactions", table =>
            {
                table.HasCheckConstraint("CK_ai_credit_transactions_change", "[credit_change] <> 0");
            });
            entity.HasOne(x => x.User).WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Subscription).WithMany().HasForeignKey(x => x.SubscriptionId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Request).WithMany().HasForeignKey(x => x.RequestId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.Reason).HasMaxLength(500);
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => new { x.UserId, x.Id });
        });

        modelBuilder.Entity<Merchant>(entity =>
        {
            entity.ToTable("merchants", table =>
            {
            });
            entity.HasOne(x => x.OwnerUser).WithMany().HasForeignKey(x => x.OwnerUserId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.ShopName).HasMaxLength(200);
            entity.Property(x => x.Description).HasMaxLength(4000);
            entity.Property(x => x.Status).HasMaxLength(32);
            entity.Property(x => x.Status).HasDefaultValue("pending");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => x.OwnerUserId);
            entity.HasIndex(x => x.Status);
        });

        modelBuilder.Entity<ProductCategory>(entity =>
        {
            entity.ToTable("product_categories", table =>
            {
                table.HasCheckConstraint("CK_product_categories_not_self", "[parent_id] IS NULL OR [parent_id] <> [id]");
            });
            entity.Property(x => x.Name).HasMaxLength(150);
            entity.Property(x => x.Code).HasMaxLength(150).IsRequired();
            entity.Property(x => x.Description).HasMaxLength(2000);
            entity.Property(x => x.DisplayOrder).HasDefaultValue(0);
            entity.Property(x => x.IsActive).HasDefaultValue(true);
            entity.Property(x => x.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.Property(x => x.UpdatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasOne(x => x.Parent).WithMany().HasForeignKey(x => x.ParentId).OnDelete(DeleteBehavior.NoAction);
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => x.Name).IsUnique();
            entity.HasIndex(x => x.Code).IsUnique();
            // Category IDs are already referenced by products. The Master Data migration
            // backfills existing rows and adds missing codes using generated identities.
        });

        modelBuilder.Entity<Product>(entity =>
        {
            entity.ToTable("products", table =>
            {
                table.HasCheckConstraint("CK_products_price", "[price] >= 0");
                table.HasCheckConstraint("CK_products_sizes_json", "ISJSON([sizes_json]) = 1");
                table.HasCheckConstraint("CK_products_style_tags_json", "ISJSON([style_tags_json]) = 1");
                table.HasCheckConstraint("CK_products_suitable_body_shapes_json", "ISJSON([suitable_body_shapes_json]) = 1");
                table.HasCheckConstraint("CK_products_occasions_json", "ISJSON([occasions_json]) = 1");
                table.HasCheckConstraint("CK_products_seasons_json", "ISJSON([seasons_json]) = 1");
                table.HasCheckConstraint("CK_products_tags_json", "ISJSON([tags_json]) = 1");
                table.HasCheckConstraint("CK_products_embedding_json", "[embedding_json] IS NULL OR ISJSON([embedding_json]) = 1");
            });
            entity.HasOne(x => x.Merchant).WithMany().HasForeignKey(x => x.MerchantId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Category).WithMany().HasForeignKey(x => x.CategoryId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.Name).HasMaxLength(200);
            entity.Property(x => x.Slug).HasMaxLength(200);
            entity.Property(x => x.Sku).HasMaxLength(100);
            entity.Property(x => x.Marketplace).HasMaxLength(50);
            entity.Property(x => x.Stock).HasDefaultValue(0);
            entity.Property(x => x.ImageUsageConfirmed).HasDefaultValue(false);
            entity.Property(x => x.Price).HasPrecision(18, 2);
            entity.Property(x => x.ExternalUrl).HasMaxLength(2048);
            entity.Property(x => x.Status).HasMaxLength(32);
            entity.Property(x => x.Status).HasDefaultValue("active");
            entity.Property(x => x.Currency).HasMaxLength(3);
            entity.Property(x => x.Currency).HasDefaultValue("VND");
            entity.Property(x => x.Description).HasMaxLength(4000);
            entity.Property(x => x.Brand).HasMaxLength(150);
            entity.Property(x => x.Gender).HasMaxLength(32);
            entity.Property(x => x.GarmentType).HasMaxLength(80);
            entity.Property(x => x.Color).HasMaxLength(80);
            entity.Property(x => x.Material).HasMaxLength(200);
            entity.Property(x => x.Pattern).HasMaxLength(80);
            entity.Property(x => x.Fit).HasMaxLength(80);
            entity.HasOne(x => x.Style).WithMany().HasForeignKey(x => x.StyleId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.SizesJson).HasColumnType("nvarchar(max)");
            entity.Property(x => x.StyleTagsJson).HasColumnType("nvarchar(max)");
            entity.Property(x => x.SuitableBodyShapesJson).HasColumnType("nvarchar(max)");
            entity.Property(x => x.OccasionsJson).HasColumnType("nvarchar(max)");
            entity.Property(x => x.SeasonsJson).HasColumnType("nvarchar(max)");
            entity.Property(x => x.TagsJson).HasColumnType("nvarchar(max)");
            entity.Property(x => x.EmbeddingJson).HasColumnType("nvarchar(max)");
            entity.Property(x => x.EmbeddingModel).HasMaxLength(150);
            entity.Property(x => x.IsAvailable).HasDefaultValue(true);
            entity.Property(x => x.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.Property(x => x.UpdatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => new { x.Status, x.IsAvailable, x.CategoryId, x.Price });
            entity.HasIndex(x => new { x.Gender, x.GarmentType });
            entity.HasIndex(x => x.Brand);
            entity.HasIndex(x => x.Slug).IsUnique().HasFilter("[slug] IS NOT NULL");
            entity.HasIndex(x => x.Sku).IsUnique().HasFilter("[sku] IS NOT NULL");
        });

        modelBuilder.Entity<ProductImage>(entity =>
        {
            entity.ToTable("product_images", table =>
            {
                table.HasCheckConstraint("CK_product_images_sort_order", "[sort_order] >= 0");
            });
            entity.HasOne(x => x.Product).WithMany().HasForeignKey(x => x.ProductId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.ImageUrl).HasColumnType("nvarchar(max)");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => new { x.ProductId, x.SortOrder }).IsUnique();
        });

        modelBuilder.Entity<Campaign>(entity =>
        {
            entity.ToTable("campaigns", table =>
            {
                table.HasCheckConstraint("CK_campaigns_dates", "[end_at] > [start_at]");
                table.HasCheckConstraint("CK_campaigns_budget", "[max_budget] > 0");
                table.HasCheckConstraint("CK_campaigns_boost_tier", "[boost_tier] IN ('Standard', 'Pro', 'Premium')");
                table.HasCheckConstraint("CK_campaigns_spent_budget", "[spent_budget] >= 0");
            });
            entity.HasOne(x => x.Merchant).WithMany().HasForeignKey(x => x.MerchantId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.Name).HasMaxLength(200);
            entity.Property(x => x.Status).HasMaxLength(32);
            entity.Property(x => x.Status).HasDefaultValue("draft");
            entity.Property(x => x.PlacementLocation).HasMaxLength(100);
            entity.Property(x => x.MaxBudget).HasPrecision(18, 2);
            entity.Property(x => x.BoostTier).HasMaxLength(32).HasDefaultValue("Standard");
            entity.Property(x => x.SpentBudget).HasPrecision(18, 2).HasDefaultValue(0m);
            entity.Property(x => x.ImageUrl).HasMaxLength(2048);
            entity.Property(x => x.Caption).HasMaxLength(4000);
            entity.Property(x => x.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => new { x.Status, x.StartAt, x.EndAt });
        });

        modelBuilder.Entity<CampaignProduct>(entity =>
        {
            entity.ToTable("campaign_products", table =>
            {
            });
            entity.HasOne(x => x.Campaign).WithMany().HasForeignKey(x => x.CampaignId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Product).WithMany().HasForeignKey(x => x.ProductId).OnDelete(DeleteBehavior.NoAction);
            entity.HasKey(x => new { x.CampaignId, x.ProductId });
        });

        modelBuilder.Entity<CampaignStyleTag>(entity =>
        {
            entity.ToTable("campaign_style_tags");
            entity.HasOne(x => x.Campaign).WithMany().HasForeignKey(x => x.CampaignId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Style).WithMany().HasForeignKey(x => x.StyleId).OnDelete(DeleteBehavior.NoAction);
            entity.HasKey(x => new { x.CampaignId, x.StyleId });
        });

        modelBuilder.Entity<CampaignImpression>(entity =>
        {
            entity.ToTable("campaign_impressions", table =>
            {
            });
            entity.HasOne(x => x.Campaign).WithMany().HasForeignKey(x => x.CampaignId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Product).WithMany().HasForeignKey(x => x.ProductId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.User).WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.OccurredAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => new { x.CampaignId, x.OccurredAt });
        });

        modelBuilder.Entity<CampaignClick>(entity =>
        {
            entity.ToTable("campaign_clicks", table =>
            {
            });
            entity.HasOne(x => x.Campaign).WithMany().HasForeignKey(x => x.CampaignId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Product).WithMany().HasForeignKey(x => x.ProductId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.User).WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Impression).WithMany().HasForeignKey(x => x.ImpressionId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.OccurredAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => new { x.CampaignId, x.OccurredAt });
        });

        modelBuilder.Entity<CatalogLook>(entity =>
        {
            entity.ToTable("catalog_looks");
            entity.HasKey(x => x.Id);
            entity.Property(x => x.Title).HasMaxLength(150).IsRequired();
            entity.Property(x => x.Caption).HasMaxLength(2000).IsRequired();
            entity.Property(x => x.ImageUrl).HasColumnType("nvarchar(max)").IsRequired();
            entity.Property(x => x.AuthorId).HasMaxLength(150).IsRequired();
            entity.Property(x => x.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasIndex(x => x.CreatedAt);
        });

        modelBuilder.Entity<CatalogLookPin>(entity =>
        {
            entity.ToTable("catalog_look_pins", table =>
                table.HasCheckConstraint("CK_catalog_look_pins_position", "[x] >= 0 AND [x] <= 1 AND [y] >= 0 AND [y] <= 1"));
            entity.HasKey(x => x.Id);
            entity.Property(x => x.X).HasPrecision(9, 6);
            entity.Property(x => x.Y).HasPrecision(9, 6);
            entity.HasIndex(x => new { x.LookId, x.ProductId }).IsUnique();
            entity.HasOne(x => x.Look).WithMany(x => x.Pins).HasForeignKey(x => x.LookId).OnDelete(DeleteBehavior.Cascade);
            entity.HasOne(x => x.Product).WithMany().HasForeignKey(x => x.ProductId).OnDelete(DeleteBehavior.Restrict);
        });

        modelBuilder.Entity<CatalogStoreSettings>(entity =>
        {
            entity.ToTable("catalog_store_settings");
            entity.HasKey(x => x.Id);
            entity.Property(x => x.StoreName).HasMaxLength(150).IsRequired();
            entity.Property(x => x.Revision).IsConcurrencyToken();
            entity.HasOne<Merchant>().WithMany().HasForeignKey(x => x.MerchantId).OnDelete(DeleteBehavior.NoAction);
            entity.HasIndex(x => x.MerchantId).IsUnique();
            entity.HasData(new CatalogStoreSettings { Id = 1 });
        });

        modelBuilder.Entity<ExternalProduct>(entity =>
        {
            entity.ToTable("external_products", table =>
            {
                table.HasCheckConstraint("CK_external_products_price", "[price] >= 0");
                table.HasCheckConstraint("CK_external_products_sizes_json", "ISJSON([sizes_json]) = 1");
                table.HasCheckConstraint("CK_external_products_style_tags_json", "ISJSON([style_tags_json]) = 1");
                table.HasCheckConstraint("CK_external_products_suitable_body_shapes_json", "ISJSON([suitable_body_shapes_json]) = 1");
                table.HasCheckConstraint("CK_external_products_occasions_json", "ISJSON([occasions_json]) = 1");
                table.HasCheckConstraint("CK_external_products_seasons_json", "ISJSON([seasons_json]) = 1");
                table.HasCheckConstraint("CK_external_products_tags_json", "ISJSON([tags_json]) = 1");
                table.HasCheckConstraint("CK_external_products_embedding_json", "[embedding_json] IS NULL OR ISJSON([embedding_json]) = 1");
            });
            entity.Property(x => x.Source).HasMaxLength(64);
            entity.Property(x => x.SourceProductCode).HasMaxLength(200);
            entity.HasOne(x => x.Category).WithMany().HasForeignKey(x => x.CategoryId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.Name).HasMaxLength(200);
            entity.Property(x => x.Price).HasPrecision(18, 2);
            entity.Property(x => x.ProductUrl).HasMaxLength(2048);
            entity.Property(x => x.ImageUrl).HasMaxLength(2048);
            entity.Property(x => x.Currency).HasMaxLength(3);
            entity.Property(x => x.Currency).HasDefaultValue("VND");
            entity.Property(x => x.Status).HasMaxLength(32);
            entity.Property(x => x.Status).HasDefaultValue("active");
            entity.Property(x => x.Description).HasMaxLength(4000);
            entity.Property(x => x.Brand).HasMaxLength(150);
            entity.Property(x => x.Gender).HasMaxLength(32);
            entity.Property(x => x.GarmentType).HasMaxLength(80);
            entity.Property(x => x.Color).HasMaxLength(80);
            entity.Property(x => x.Material).HasMaxLength(200);
            entity.Property(x => x.Pattern).HasMaxLength(80);
            entity.Property(x => x.Fit).HasMaxLength(80);
            entity.HasOne(x => x.Style).WithMany().HasForeignKey(x => x.StyleId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.SizesJson).HasColumnType("nvarchar(max)");
            entity.Property(x => x.StyleTagsJson).HasColumnType("nvarchar(max)");
            entity.Property(x => x.SuitableBodyShapesJson).HasColumnType("nvarchar(max)");
            entity.Property(x => x.OccasionsJson).HasColumnType("nvarchar(max)");
            entity.Property(x => x.SeasonsJson).HasColumnType("nvarchar(max)");
            entity.Property(x => x.TagsJson).HasColumnType("nvarchar(max)");
            entity.Property(x => x.EmbeddingJson).HasColumnType("nvarchar(max)");
            entity.Property(x => x.EmbeddingModel).HasMaxLength(150);
            entity.Property(x => x.IsAvailable).HasDefaultValue(true);
            entity.Property(x => x.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.Property(x => x.UpdatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => new { x.Source, x.SourceProductCode }).IsUnique();
            entity.HasIndex(x => new { x.Status, x.IsAvailable, x.CategoryId, x.Price });
            entity.HasIndex(x => new { x.Gender, x.GarmentType });
        });

    }
}
