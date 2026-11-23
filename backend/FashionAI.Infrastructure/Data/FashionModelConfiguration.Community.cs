using FashionAI.Core.Entities;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Data;

internal static partial class FashionModelConfiguration
{
    private static void ConfigureCommunity(ModelBuilder modelBuilder)
    {
        modelBuilder.Entity<Follow>(entity =>
        {
            entity.ToTable("follows", table =>
            {
                table.HasCheckConstraint("CK_follows_not_self", "[follower_id] <> [following_id]");
            });
            entity.HasOne(x => x.Follower).WithMany().HasForeignKey(x => x.FollowerId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Following).WithMany().HasForeignKey(x => x.FollowingId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasKey(x => new { x.FollowerId, x.FollowingId });
        });

        modelBuilder.Entity<Post>(entity =>
        {
            entity.ToTable("posts", table =>
            {
                table.HasCheckConstraint("CK_posts_nsfw_score_range", "[nsfw_score] >= 0 AND [nsfw_score] <= 1");
                table.HasCheckConstraint("CK_posts_toxic_score_range", "[toxic_score] >= 0 AND [toxic_score] <= 1");
            });
            entity.HasOne(x => x.User).WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.Caption).HasColumnType("nvarchar(max)");
            entity.Property(x => x.Visibility).HasMaxLength(32);
            entity.Property(x => x.Visibility).HasDefaultValue("public");
            entity.Property(x => x.Status).HasMaxLength(32);
            entity.Property(x => x.Status).HasDefaultValue("active");
            entity.Property(x => x.NsfwScore).HasPrecision(5, 4).HasDefaultValue(0m);
            entity.Property(x => x.ToxicScore).HasPrecision(5, 4).HasDefaultValue(0m);
            entity.Property(x => x.AiModerationFlags).HasMaxLength(1000);
            entity.Property(x => x.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => new { x.UserId, x.CreatedAt });
            entity.HasIndex(x => new { x.Status, x.Visibility, x.CreatedAt });
        });

        modelBuilder.Entity<PostProduct>(entity =>
        {
            entity.ToTable("post_products", table =>
            {
            });
            entity.HasOne(x => x.Post).WithMany().HasForeignKey(x => x.PostId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Product).WithMany().HasForeignKey(x => x.ProductId).OnDelete(DeleteBehavior.NoAction);
            entity.HasKey(x => new { x.PostId, x.ProductId });
        });

        modelBuilder.Entity<PostSave>(entity =>
        {
            entity.ToTable("post_saves", table =>
            {
            });
            entity.HasOne(x => x.Post).WithMany().HasForeignKey(x => x.PostId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.User).WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasKey(x => new { x.PostId, x.UserId });
            entity.HasIndex(x => new { x.UserId, x.CreatedAt });
        });

        modelBuilder.Entity<PostLike>(entity =>
        {
            entity.ToTable("post_likes", table =>
            {
            });
            entity.HasOne(x => x.Post).WithMany().HasForeignKey(x => x.PostId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.User).WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasKey(x => new { x.PostId, x.UserId });
        });

        modelBuilder.Entity<CommentLike>(entity =>
        {
            entity.ToTable("CommentLikes");
            entity.HasKey(x => new { x.CommentId, x.UserId });
            entity.HasOne(x => x.Comment).WithMany().HasForeignKey(x => x.CommentId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.User).WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
        });

        modelBuilder.Entity<Comment>(entity =>
        {
            entity.ToTable("comments", table =>
            {
                table.HasCheckConstraint("CK_comments_not_self", "[parent_id] IS NULL OR [parent_id] <> [id]");
            });
            entity.HasOne(x => x.Post).WithMany().HasForeignKey(x => x.PostId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.User).WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Parent).WithMany().HasForeignKey(x => x.ParentId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.Content).HasMaxLength(4000);
            entity.Property(x => x.IsDeleted).HasDefaultValue(false);
            entity.Property(x => x.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => new { x.PostId, x.CreatedAt });
        });

        modelBuilder.Entity<PostImage>(entity =>
        {
            entity.ToTable("post_images", table =>
            {
                table.HasCheckConstraint("CK_post_images_sort_order", "[sort_order] >= 0");
            });
            entity.HasOne(x => x.Post).WithMany().HasForeignKey(x => x.PostId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.ImageUrl).HasColumnType("nvarchar(max)");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => new { x.PostId, x.SortOrder }).IsUnique();
        });

        modelBuilder.Entity<PostProductTag>(entity =>
        {
            entity.ToTable("post_product_tags", table =>
            {
                table.HasCheckConstraint("CK_post_product_tags_position_x", "[position_x] >= 0 AND [position_x] <= 1");
                table.HasCheckConstraint("CK_post_product_tags_position_y", "[position_y] >= 0 AND [position_y] <= 1");
            });
            entity.HasKey(x => x.Id);
            entity.Property(x => x.PositionX).HasPrecision(9, 8);
            entity.Property(x => x.PositionY).HasPrecision(9, 8);
            entity.HasOne<Post>().WithMany().HasForeignKey(x => x.PostId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne<PostImage>().WithMany().HasForeignKey(x => x.PostImageId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne<Product>().WithMany().HasForeignKey(x => x.ProductId).OnDelete(DeleteBehavior.NoAction);
            entity.HasIndex(x => new { x.PostId, x.Id });
        });

        modelBuilder.Entity<Hashtag>(entity =>
        {
            entity.ToTable("hashtags", table =>
            {
            });
            entity.Property(x => x.Name).HasMaxLength(100);
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => x.Name).IsUnique();
        });

        modelBuilder.Entity<PostHashtag>(entity =>
        {
            entity.ToTable("post_hashtags", table =>
            {
            });
            entity.HasOne(x => x.Post).WithMany().HasForeignKey(x => x.PostId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Hashtag).WithMany().HasForeignKey(x => x.HashtagId).OnDelete(DeleteBehavior.NoAction);
            entity.HasKey(x => new { x.PostId, x.HashtagId });
        });

        modelBuilder.Entity<Report>(entity =>
        {
            entity.ToTable("reports", table =>
            {
                table.HasCheckConstraint("CK_reports_target", "([post_id] IS NOT NULL AND [comment_id] IS NULL) OR ([post_id] IS NULL AND [comment_id] IS NOT NULL)");
            });
            entity.HasOne(x => x.Reporter).WithMany().HasForeignKey(x => x.ReporterId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Post).WithMany().HasForeignKey(x => x.PostId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Comment).WithMany().HasForeignKey(x => x.CommentId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.Reason).HasMaxLength(2000);
            entity.Property(x => x.Status).HasMaxLength(32);
            entity.Property(x => x.Status).HasDefaultValue("pending");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => x.Status);
        });

        modelBuilder.Entity<AdminModerationAction>(entity =>
        {
            entity.ToTable("admin_moderation_actions", table =>
            {
            });
            entity.HasOne(x => x.AdminUser).WithMany().HasForeignKey(x => x.AdminUserId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Report).WithMany().HasForeignKey(x => x.ReportId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Post).WithMany().HasForeignKey(x => x.PostId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.TargetUser).WithMany().HasForeignKey(x => x.TargetUserId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Merchant).WithMany().HasForeignKey(x => x.MerchantId).OnDelete(DeleteBehavior.NoAction);
            entity.Property(x => x.Action).HasMaxLength(100);
            entity.Property(x => x.Reason).HasMaxLength(2000);
            entity.Property(x => x.CreatedAt).HasDefaultValueSql("SYSUTCDATETIME()");
            entity.HasKey(x => x.Id);
            entity.HasIndex(x => new { x.AdminUserId, x.CreatedAt });
            entity.HasIndex(x => new { x.PostId, x.CreatedAt });
        });

    }
}
