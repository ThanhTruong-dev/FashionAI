using FashionAI.Core.Entities;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Data;

public class AppDbContext(DbContextOptions<AppDbContext> options) : DbContext(options)
{
    public DbSet<User> Users => Set<User>();
    public DbSet<PaymentOrder> PaymentOrders => Set<PaymentOrder>();
    public DbSet<SePayTransaction> SePayTransactions => Set<SePayTransaction>();

    public DbSet<Role> Roles => Set<Role>();
    public DbSet<UserRole> UserRoles => Set<UserRole>();
    public DbSet<PasswordResetToken> PasswordResetTokens => Set<PasswordResetToken>();
    public DbSet<UserProfile> UserProfiles => Set<UserProfile>();
    public DbSet<FashionProfile> FashionProfiles => Set<FashionProfile>();
    public DbSet<FashionProfileStyle> FashionProfileStyles => Set<FashionProfileStyle>();
    public DbSet<Follow> Follows => Set<Follow>();
    public DbSet<Post> Posts => Set<Post>();
    public DbSet<PostProduct> PostProducts => Set<PostProduct>();
    public DbSet<PostSave> PostSaves => Set<PostSave>();
    public DbSet<PostLike> PostLikes => Set<PostLike>();
    public DbSet<Comment> Comments => Set<Comment>();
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
    public DbSet<CampaignImpression> CampaignImpressions => Set<CampaignImpression>();
    public DbSet<CampaignClick> CampaignClicks => Set<CampaignClick>();
    public DbSet<AiAnalysisRequest> AiAnalysisRequests => Set<AiAnalysisRequest>();
    public DbSet<AiRecommendationRun> AiRecommendationRuns => Set<AiRecommendationRun>();
    public DbSet<AiRecommendationItem> AiRecommendationItems => Set<AiRecommendationItem>();
    public DbSet<AiFeedback> AiFeedback => Set<AiFeedback>();
    public DbSet<ProductTrendAnalysis> ProductTrendAnalyses => Set<ProductTrendAnalysis>();
    public DbSet<SavedOutfit> SavedOutfits => Set<SavedOutfit>();
    public DbSet<Style> Styles => Set<Style>();
    public DbSet<AdminModerationAction> AdminModerationActions => Set<AdminModerationAction>();
    public DbSet<ExternalProduct> ExternalProducts => Set<ExternalProduct>();
    public DbSet<AiRecommendationEvent> AiRecommendationEvents => Set<AiRecommendationEvent>();
    public DbSet<UserSession> UserSessions => Set<UserSession>();
    public DbSet<DataExportRequest> DataExportRequests => Set<DataExportRequest>();
    public DbSet<AccountDeletionRequest> AccountDeletionRequests => Set<AccountDeletionRequest>();
    public DbSet<ExternalLogin> ExternalLogins => Set<ExternalLogin>();
    public DbSet<Occasion> Occasions => Set<Occasion>();
    public DbSet<CommentLike> CommentLikes => Set<CommentLike>();
    public DbSet<PostProductTag> PostProductTags => Set<PostProductTag>();
    public DbSet<CampaignStyleTag> CampaignStyleTags => Set<CampaignStyleTag>();
    public DbSet<MerchantAgreement> MerchantAgreements => Set<MerchantAgreement>();
    public DbSet<MerchantSupportTicket> MerchantSupportTickets => Set<MerchantSupportTicket>();
    public DbSet<MerchantSupportMessage> MerchantSupportMessages => Set<MerchantSupportMessage>();
    public DbSet<MerchantSupportRead> MerchantSupportReads => Set<MerchantSupportRead>();
    public DbSet<CatalogLook> CatalogLooks => Set<CatalogLook>();
    public DbSet<CatalogLookPin> CatalogLookPins => Set<CatalogLookPin>();
    public DbSet<CatalogStoreSettings> CatalogStoreSettings => Set<CatalogStoreSettings>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);
        FashionModelConfiguration.Configure(modelBuilder);
        modelBuilder.Entity<MerchantSupportTicket>(entity =>
        {
            entity.ToTable("MerchantSupportTickets");
            entity.HasKey(x => x.Id);
            entity.Property(x => x.Subject).HasMaxLength(200).IsRequired();
            entity.Property(x => x.Category).HasMaxLength(30).IsRequired();
            entity.Property(x => x.Status).HasMaxLength(20).IsRequired();
            entity.HasIndex(x => new { x.MerchantId, x.UpdatedAt });
            entity.HasIndex(x => x.UpdatedAt);
            entity.HasOne(x => x.Merchant).WithMany().HasForeignKey(x => x.MerchantId).OnDelete(DeleteBehavior.NoAction);
        });
        modelBuilder.Entity<MerchantSupportMessage>(entity =>
        {
            entity.ToTable("MerchantSupportMessages");
            entity.HasKey(x => x.Id);
            entity.Property(x => x.Content).HasMaxLength(10000).IsRequired();
            entity.Property(x => x.SenderRole).HasMaxLength(20).IsRequired();
            entity.HasIndex(x => new { x.TicketId, x.Id });
            entity.HasOne(x => x.Ticket).WithMany().HasForeignKey(x => x.TicketId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.SenderUser).WithMany().HasForeignKey(x => x.SenderUserId).OnDelete(DeleteBehavior.NoAction);
        });
        modelBuilder.Entity<MerchantSupportRead>(entity =>
        {
            entity.ToTable("MerchantSupportReads");
            entity.HasKey(x => new { x.TicketId, x.UserId });
            entity.HasOne(x => x.Ticket).WithMany().HasForeignKey(x => x.TicketId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.User).WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
        });
        modelBuilder.Entity<ExternalLogin>(entity =>
        {
            entity.ToTable("ExternalLogins");
            entity.HasKey(x => x.Id);
            entity.Property(x => x.Provider).HasMaxLength(30).IsRequired();
            entity.Property(x => x.Subject).HasMaxLength(255).IsRequired();
            entity.HasIndex(x => new { x.Provider, x.Subject }).IsUnique();
            entity.HasIndex(x => new { x.UserId, x.Provider }).IsUnique();
            entity.HasOne(x => x.User).WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
        });
        modelBuilder.Entity<MerchantAgreement>(entity =>
        {
            entity.ToTable("MerchantAgreements");
            entity.HasKey(x => x.Id);
            entity.Property(x => x.Version).HasMaxLength(40).IsRequired();
            entity.Property(x => x.LegalName).HasMaxLength(150).IsRequired();
            entity.Property(x => x.ContactPhone).HasMaxLength(30).IsRequired();
            entity.Property(x => x.ContractText).IsRequired();
            entity.Property(x => x.ContractSha256).HasMaxLength(64).IsRequired();
            entity.Property(x => x.AcceptedIp).HasMaxLength(64).IsRequired();
            entity.HasIndex(x => new { x.UserId, x.Version }).IsUnique();
            entity.HasOne(x => x.User).WithMany().HasForeignKey(x => x.UserId).OnDelete(DeleteBehavior.NoAction);
            entity.HasOne(x => x.Merchant).WithMany().HasForeignKey(x => x.MerchantId).OnDelete(DeleteBehavior.NoAction);
        });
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
