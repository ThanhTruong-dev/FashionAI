using FashionAI.Core.DTOs.Campaigns;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Repositories;

public sealed class CampaignRepository(AppDbContext dbContext) : ICampaignRepository
{
    public Task<int> CompleteExpiredAsync(DateTime utcNow, CancellationToken cancellationToken) =>
        dbContext.Campaigns
            .Where(campaign => campaign.Status == "active" && campaign.EndAt <= utcNow)
            .ExecuteUpdateAsync(update => update.SetProperty(campaign => campaign.Status, "expired"), cancellationToken);

    public async Task<TrackCampaignClickResponse?> TrackClickAsync(int? userId, TrackCampaignClickRequest request, CancellationToken cancellationToken)
    {
        var now = DateTime.UtcNow;
        var campaignState = await ResolveActiveCampaignAsync(request.CampaignId, request.ProductId, now, cancellationToken);
        if (campaignState is null)
            return null;

        dbContext.CampaignClicks.Add(new CampaignClick
        {
            CampaignId = campaignState.Id,
            ProductId = request.ProductId,
            UserId = userId,
            OccurredAt = now
        });
        await dbContext.SaveChangesAsync(cancellationToken);

        return new TrackCampaignClickResponse(campaignState.Id, request.ProductId, 0m,
            campaignState.SpentBudget, campaignState.MaxBudget, campaignState.Status);
    }

    public async Task<TrackCampaignImpressionResponse?> TrackImpressionAsync(int? userId, TrackCampaignImpressionRequest request, CancellationToken cancellationToken)
    {
        var now = DateTime.UtcNow;
        var campaignState = await ResolveActiveCampaignAsync(request.CampaignId, request.ProductId, now, cancellationToken);
        if (campaignState is null)
            return null;

        dbContext.CampaignImpressions.Add(new CampaignImpression
        {
            CampaignId = campaignState.Id,
            ProductId = request.ProductId,
            UserId = userId,
            OccurredAt = now
        });
        await dbContext.SaveChangesAsync(cancellationToken);

        return new TrackCampaignImpressionResponse(campaignState.Id, request.ProductId);
    }

    private sealed record ActiveCampaignState(int Id, decimal SpentBudget, decimal MaxBudget, string Status, string? BoostTier);

    private async Task<ActiveCampaignState?> ResolveActiveCampaignAsync(
        int? requestedCampaignId,
        int productId,
        DateTime now,
        CancellationToken cancellationToken)
    {
        var query = dbContext.Campaigns.AsNoTracking()
            .Where(campaign => campaign.Status == "active" &&
                campaign.StartAt <= now && campaign.EndAt > now &&
                dbContext.CampaignProducts.Any(link => link.CampaignId == campaign.Id && link.ProductId == productId));

        if (requestedCampaignId is > 0)
        {
            query = query.Where(campaign => campaign.Id == requestedCampaignId.Value);
        }

        var candidates = await query
            .Select(campaign => new ActiveCampaignState(campaign.Id, campaign.SpentBudget, campaign.MaxBudget, campaign.Status, campaign.BoostTier))
            .ToListAsync(cancellationToken);

        if (candidates.Count == 0)
            return null;

        return candidates
            .OrderByDescending(c => CampaignPricing.GetBoostRank(CampaignPricing.NormalizeBoostTier(c.BoostTier)))
            .ThenByDescending(c => c.Id)
            .First();
    }

    public Task<int?> FindMerchantIdByOwnerAsync(int userId, CancellationToken cancellationToken) =>
        dbContext.Merchants
            .Where(merchant => merchant.OwnerUserId == userId)
            .Select(merchant => (int?)merchant.Id)
            .SingleOrDefaultAsync(cancellationToken);

    public Task<int?> FindApprovedMerchantIdByOwnerAsync(int userId, CancellationToken cancellationToken) =>
        dbContext.Merchants
            .Where(merchant => merchant.OwnerUserId == userId &&
                (merchant.Status == "verified" || merchant.Status == "active"))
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

    public async Task<CampaignResponse?> CreateAsync(
        CreateCampaignRequest request,
        int merchantId,
        CancellationToken cancellationToken)
    {
        var selectedIds = request.ProductIds.Distinct().ToArray();
        await using var transaction = request.IsDraft
            ? null
            : await dbContext.Database.BeginTransactionAsync(cancellationToken);
        if (transaction is not null)
        {
            await CampaignProductAvailability.LockMerchantAsync(dbContext, merchantId, cancellationToken);
            if (await CampaignProductAvailability.HasConflictAsync(dbContext, selectedIds, null, DateTime.UtcNow,
                cancellationToken, includePaymentReservations: true, includeRecentSubmissions: true))
                return null;
        }

        var pricing = CampaignPricing.Calculate(request.StartAt, request.EndAt, request.BoostTier);
        var campaign = new Campaign
        {
            MerchantId = merchantId,
            Name = request.CampaignName.Trim(),
            StartAt = request.StartAt,
            EndAt = request.EndAt,
            Status = request.IsDraft ? "draft" : "pending_payment",
            PlacementLocation = request.PlacementLocation.Trim(),
            MaxBudget = pricing.TotalAmountVnd,
            BoostTier = pricing.NormalizedTier,
            ImageUrl = (request.ImageUrl ?? string.Empty).Trim(),
            Caption = (request.Caption ?? string.Empty).Trim(),
            CreatedAt = DateTime.UtcNow
        };

        dbContext.Campaigns.Add(campaign);
        foreach (var productId in selectedIds)
            dbContext.CampaignProducts.Add(new CampaignProduct { Campaign = campaign, ProductId = productId });
        foreach (var styleId in request.StyleTagIds.Distinct())
            dbContext.CampaignStyleTags.Add(new CampaignStyleTag { Campaign = campaign, StyleId = styleId });

        await dbContext.SaveChangesAsync(cancellationToken);
        if (transaction is not null)
            await transaction.CommitAsync(cancellationToken);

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
            DisplayStatus = campaign.Status,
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

        var displayStatus = CampaignLifecycle.DisplayStatusAt(DateTime.UtcNow).Compile(preferInterpretation: true);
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
                DisplayStatus = displayStatus(c),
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
            DisplayStatus = CampaignLifecycle.DisplayStatusAt(DateTime.UtcNow).Compile(preferInterpretation: true)(campaign),
            ImpressionsCount = impressionsCount,
            ClicksCount = clicksCount,
            CTR = impressionsCount == 0 ? 0 : (double)clicksCount / impressionsCount * 100,
            CreatedAt = campaign.CreatedAt
        };
    }
}
