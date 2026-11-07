using FashionAI.Core.Entities;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Data;

public class AppDbContext(DbContextOptions<AppDbContext> options) : DbContext(options)
{
    public DbSet<User> Users => Set<User>();
    public DbSet<Role> Roles => Set<Role>();
    public DbSet<UserRole> UserRoles => Set<UserRole>();
    public DbSet<PasswordResetToken> PasswordResetTokens => Set<PasswordResetToken>();
    public DbSet<UserProfile> UserProfiles => Set<UserProfile>();
    public DbSet<UserSession> UserSessions => Set<UserSession>();
    public DbSet<DataExportRequest> DataExportRequests => Set<DataExportRequest>();
    public DbSet<AccountDeletionRequest> AccountDeletionRequests => Set<AccountDeletionRequest>();
    public DbSet<FashionProfile> FashionProfiles => Set<FashionProfile>();
    public DbSet<FashionProfileStyle> FashionProfileStyles => Set<FashionProfileStyle>();
    public DbSet<Follow> Follows => Set<Follow>();
    public DbSet<Post> Posts => Set<Post>();
    public DbSet<PostProduct> PostProducts => Set<PostProduct>();
    public DbSet<PostProductTag> PostProductTags => Set<PostProductTag>();
    public DbSet<PostSave> PostSaves => Set<PostSave>();
    public DbSet<PostLike> PostLikes => Set<PostLike>();
    public DbSet<Comment> Comments => Set<Comment>();
    public DbSet<CommentLike> CommentLikes => Set<CommentLike>();
    public DbSet<PostImage> PostImages => Set<PostImage>();
    public DbSet<Hashtag> Hashtags => Set<Hashtag>();
    public DbSet<PostHashtag> PostHashtags => Set<PostHashtag>();
    public DbSet<Report> Reports => Set<Report>();
    public DbSet<VipPlan> VipPlans => Set<VipPlan>();
    public DbSet<VipSubscription> VipSubscriptions => Set<VipSubscription>();
    public DbSet<AiCreditTransaction> AiCreditTransactions => Set<AiCreditTransaction>();
    public DbSet<Merchant> Merchants => Set<Merchant>();
    public DbSet<ProductCategory> ProductCategories => Set<ProductCategory>();
    public DbSet<Product> Products => Set<Product>();
    public DbSet<ProductImage> ProductImages => Set<ProductImage>();
    public DbSet<Campaign> Campaigns => Set<Campaign>();
    public DbSet<CampaignProduct> CampaignProducts => Set<CampaignProduct>();
    public DbSet<CampaignStyleTag> CampaignStyleTags => Set<CampaignStyleTag>();
    public DbSet<CampaignImpression> CampaignImpressions => Set<CampaignImpression>();
    public DbSet<CampaignClick> CampaignClicks => Set<CampaignClick>();
    public DbSet<AiAnalysisRequest> AiAnalysisRequests => Set<AiAnalysisRequest>();
    public DbSet<AiRecommendationRun> AiRecommendationRuns => Set<AiRecommendationRun>();
    public DbSet<AiRecommendationItem> AiRecommendationItems => Set<AiRecommendationItem>();
    public DbSet<AiFeedback> AiFeedback => Set<AiFeedback>();
    public DbSet<SavedOutfit> SavedOutfits => Set<SavedOutfit>();
    public DbSet<Style> Styles => Set<Style>();
    public DbSet<Occasion> Occasions => Set<Occasion>();
    public DbSet<AdminModerationAction> AdminModerationActions => Set<AdminModerationAction>();
    public DbSet<ExternalProduct> ExternalProducts => Set<ExternalProduct>();
    public DbSet<AiRecommendationEvent> AiRecommendationEvents => Set<AiRecommendationEvent>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);
        FashionModelConfiguration.Configure(modelBuilder);
    }

    public override int SaveChanges(bool acceptAllChangesOnSuccess)
    {
        SetProductUpdateTimes();
        return base.SaveChanges(acceptAllChangesOnSuccess);
    }

    public override Task<int> SaveChangesAsync(bool acceptAllChangesOnSuccess, CancellationToken cancellationToken = default)
    {
        SetProductUpdateTimes();
        return base.SaveChangesAsync(acceptAllChangesOnSuccess, cancellationToken);
    }

    private void SetProductUpdateTimes()
    {
        var now = DateTime.UtcNow;
        foreach (var entry in ChangeTracker.Entries<Product>().Where(e => e.State == EntityState.Modified))
            entry.Entity.UpdatedAt = now;
        foreach (var entry in ChangeTracker.Entries<ExternalProduct>().Where(e => e.State == EntityState.Modified))
            entry.Entity.UpdatedAt = now;
    }
}
