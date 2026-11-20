using FashionAI.Core.DTOs.Campaigns;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Repositories;

public sealed class CampaignRepository(AppDbContext dbContext) : ICampaignRepository
{
    private const decimal ClickCostVnd = 1000m;

    public async Task<TrackCampaignClickResponse?> TrackClickAsync(int? userId, TrackCampaignClickRequest request, CancellationToken cancellationToken)
    {
        var now = DateTime.UtcNow;
        await using var transaction = await dbContext.Database.BeginTransactionAsync(cancellationToken);
        var updated = await dbContext.Campaigns
            .Where(campaign => campaign.Id == request.CampaignId && campaign.Status == "active" &&
                campaign.StartAt <= now && campaign.EndAt > now && campaign.SpentBudget < campaign.MaxBudget &&
                dbContext.CampaignProducts.Any(link => link.CampaignId == campaign.Id && link.ProductId == request.ProductId))
            .ExecuteUpdateAsync(update => update
                .SetProperty(campaign => campaign.SpentBudget, campaign => campaign.SpentBudget + ClickCostVnd)
                .SetProperty(campaign => campaign.Status, campaign => campaign.SpentBudget + ClickCostVnd >= campaign.MaxBudget ? "completed" : campaign.Status), cancellationToken);

        if (updated == 0)
        {
            await transaction.RollbackAsync(cancellationToken);
            return null;
        }

        dbContext.CampaignClicks.Add(new CampaignClick
        {
            CampaignId = request.CampaignId,
            ProductId = request.ProductId,
            UserId = userId,
            OccurredAt = now
        });
        await dbContext.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);

        var campaignState = await dbContext.Campaigns.AsNoTracking()
            .Where(campaign => campaign.Id == request.CampaignId)
            .Select(campaign => new { campaign.SpentBudget, campaign.MaxBudget, campaign.Status })
            .SingleAsync(cancellationToken);
        return new TrackCampaignClickResponse(request.CampaignId, request.ProductId, ClickCostVnd,
            campaignState.SpentBudget, campaignState.MaxBudget, campaignState.Status);
    }

    public Task<int?> FindMerchantIdByOwnerAsync(int userId, CancellationToken cancellationToken) =>
        dbContext.Merchants
            .Where(merchant => merchant.OwnerUserId == userId)
            .Select(merchant => (int?)merchant.Id)
            .SingleOrDefaultAsync(cancellationToken);

    public async Task<bool> MerchantOwnsProductsAsync(
        int merchantId,
        IReadOnlyCollection<int> productIds,
        CancellationToken cancellationToken)
    {
        if (productIds.Count == 0) return false;

        var uniqueIds = productIds.Distinct().ToArray();
        var ownedCount = await dbContext.Products
            .CountAsync(product => product.MerchantId == merchantId && uniqueIds.Contains(product.Id), cancellationToken);
        return ownedCount == uniqueIds.Length;
    }

    public async Task<bool> StylesExistAsync(IReadOnlyCollection<int> styleIds, CancellationToken cancellationToken)
    {
        if (styleIds.Count == 0) return true;

        var uniqueIds = styleIds.Distinct().ToArray();
        var activeCount = await dbContext.Styles
            .CountAsync(style => style.IsActive && uniqueIds.Contains(style.Id), cancellationToken);
        return activeCount == uniqueIds.Length;
    }

    public async Task<CampaignResponse> CreateAsync(
        CreateCampaignRequest request,
        int merchantId,
        CancellationToken cancellationToken)
    {
        var campaign = new Campaign
        {
            MerchantId = merchantId,
            Name = request.CampaignName.Trim(),
            StartAt = request.StartAt,
            EndAt = request.EndAt,
            Status = request.IsDraft ? "draft" : "pending_review",
            PlacementLocation = request.PlacementLocation.Trim(),
            MaxBudget = request.MaxBudget,
            BoostTier = string.Equals(request.BoostTier, "Pro", StringComparison.OrdinalIgnoreCase) ? "Pro"
                : string.Equals(request.BoostTier, "Premium", StringComparison.OrdinalIgnoreCase) ? "Premium" : "Standard",
            ImageUrl = request.ImageUrl.Trim(),
            Caption = request.Caption.Trim(),
            CreatedAt = DateTime.UtcNow
        };

        dbContext.Campaigns.Add(campaign);
        foreach (var productId in request.ProductIds.Distinct())
            dbContext.CampaignProducts.Add(new CampaignProduct { Campaign = campaign, ProductId = productId });
        foreach (var styleId in request.StyleTagIds.Distinct())
            dbContext.CampaignStyleTags.Add(new CampaignStyleTag { Campaign = campaign, StyleId = styleId });

        await dbContext.SaveChangesAsync(cancellationToken);

        var productIds = await dbContext.CampaignProducts
            .Where(link => link.CampaignId == campaign.Id)
            .Select(link => link.ProductId)
            .ToListAsync(cancellationToken);
        var styleTagIds = await dbContext.CampaignStyleTags
            .Where(link => link.CampaignId == campaign.Id)
            .Select(link => link.StyleId)
            .ToListAsync(cancellationToken);
        var impressionsCount = await dbContext.CampaignImpressions
            .CountAsync(impression => impression.CampaignId == campaign.Id, cancellationToken);
        var clicksCount = await dbContext.CampaignClicks
            .CountAsync(click => click.CampaignId == campaign.Id, cancellationToken);

        return new CampaignResponse
        {
            CampaignId = campaign.Id,
            MerchantId = campaign.MerchantId,
            CampaignName = campaign.Name,
            ProductIds = productIds,
            PlacementLocation = campaign.PlacementLocation,
            StartAt = campaign.StartAt,
            EndAt = campaign.EndAt,
            MaxBudget = campaign.MaxBudget,
            BoostTier = campaign.BoostTier,
            SpentBudget = campaign.SpentBudget,
            ImageUrl = campaign.ImageUrl,
            Caption = campaign.Caption,
            StyleTagIds = styleTagIds,
            Status = campaign.Status,
            ImpressionsCount = impressionsCount,
            ClicksCount = clicksCount,
            CTR = impressionsCount == 0 ? 0 : (double)clicksCount / impressionsCount * 100,
            CreatedAt = campaign.CreatedAt
        };
    }

    public async Task<IReadOnlyList<CampaignResponse>> GetMerchantCampaignsAsync(
        int merchantId,
        CancellationToken cancellationToken)
    {
        var campaigns = await dbContext.Campaigns.AsNoTracking()
            .Where(c => c.MerchantId == merchantId)
            .OrderByDescending(c => c.CreatedAt)
            .ToListAsync(cancellationToken);

        if (campaigns.Count == 0) return [];

        var campaignIds = campaigns.Select(c => c.Id).ToList();

        var productsByCampaign = await dbContext.CampaignProducts.AsNoTracking()
            .Where(cp => campaignIds.Contains(cp.CampaignId))
            .GroupBy(cp => cp.CampaignId)
            .ToDictionaryAsync(g => g.Key, g => g.Select(x => x.ProductId).ToList(), cancellationToken);

        var stylesByCampaign = await dbContext.CampaignStyleTags.AsNoTracking()
            .Where(cs => campaignIds.Contains(cs.CampaignId))
            .GroupBy(cs => cs.CampaignId)
            .ToDictionaryAsync(g => g.Key, g => g.Select(x => x.StyleId).ToList(), cancellationToken);

        var impressionsByCampaign = await dbContext.CampaignImpressions.AsNoTracking()
            .Where(ci => campaignIds.Contains(ci.CampaignId))
            .GroupBy(ci => ci.CampaignId)
            .ToDictionaryAsync(g => g.Key, g => g.Count(), cancellationToken);

        var clicksByCampaign = await dbContext.CampaignClicks.AsNoTracking()
            .Where(cc => campaignIds.Contains(cc.CampaignId))
            .GroupBy(cc => cc.CampaignId)
            .ToDictionaryAsync(g => g.Key, g => g.Count(), cancellationToken);

        return campaigns.Select(c =>
        {
            var impressions = impressionsByCampaign.GetValueOrDefault(c.Id, 0);
            var clicks = clicksByCampaign.GetValueOrDefault(c.Id, 0);
            return new CampaignResponse
            {
                CampaignId = c.Id,
                MerchantId = c.MerchantId,
                CampaignName = c.Name,
                ProductIds = productsByCampaign.GetValueOrDefault(c.Id, []),
                PlacementLocation = c.PlacementLocation,
                StartAt = c.StartAt,
                EndAt = c.EndAt,
                MaxBudget = c.MaxBudget,
                BoostTier = c.BoostTier,
                SpentBudget = c.SpentBudget,
                ImageUrl = c.ImageUrl,
                Caption = c.Caption,
                StyleTagIds = stylesByCampaign.GetValueOrDefault(c.Id, []),
                Status = c.Status,
                ImpressionsCount = impressions,
                ClicksCount = clicks,
                CTR = impressions == 0 ? 0 : (double)clicks / impressions * 100,
                CreatedAt = c.CreatedAt
            };
        }).ToList();
    }

    public async Task<CampaignResponse?> GetCampaignByIdAsync(
        int merchantId,
        int campaignId,
        CancellationToken cancellationToken)
    {
        var campaign = await dbContext.Campaigns.AsNoTracking()
            .FirstOrDefaultAsync(c => c.Id == campaignId && c.MerchantId == merchantId, cancellationToken);
        if (campaign is null) return null;

        var productIds = await dbContext.CampaignProducts.AsNoTracking()
            .Where(link => link.CampaignId == campaign.Id)
            .Select(link => link.ProductId)
            .ToListAsync(cancellationToken);

        var styleTagIds = await dbContext.CampaignStyleTags.AsNoTracking()
            .Where(link => link.CampaignId == campaign.Id)
            .Select(link => link.StyleId)
            .ToListAsync(cancellationToken);

        var impressionsCount = await dbContext.CampaignImpressions.AsNoTracking()
            .CountAsync(impression => impression.CampaignId == campaign.Id, cancellationToken);
        var clicksCount = await dbContext.CampaignClicks.AsNoTracking()
            .CountAsync(click => click.CampaignId == campaign.Id, cancellationToken);

        return new CampaignResponse
        {
            CampaignId = campaign.Id,
            MerchantId = campaign.MerchantId,
            CampaignName = campaign.Name,
            ProductIds = productIds,
            PlacementLocation = campaign.PlacementLocation,
            StartAt = campaign.StartAt,
            EndAt = campaign.EndAt,
            MaxBudget = campaign.MaxBudget,
            BoostTier = campaign.BoostTier,
            SpentBudget = campaign.SpentBudget,
            ImageUrl = campaign.ImageUrl,
            Caption = campaign.Caption,
            StyleTagIds = styleTagIds,
            Status = campaign.Status,
            ImpressionsCount = impressionsCount,
            ClicksCount = clicksCount,
            CTR = impressionsCount == 0 ? 0 : (double)clicksCount / impressionsCount * 100,
            CreatedAt = campaign.CreatedAt
        };
    }
}
