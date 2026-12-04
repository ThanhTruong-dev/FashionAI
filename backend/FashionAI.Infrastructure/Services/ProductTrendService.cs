using System.Net.Http.Json;
using System.Text.Json.Serialization;
using FashionAI.Core.Contracts.ProductTrends;
using FashionAI.Core.Entities;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Services;

public sealed class ProductTrendService(AppDbContext db, HttpClient httpClient, ILogger<ProductTrendService> logger) : IProductTrendService
{
    public async Task<ProductTrendAnalysisResult> AnalyzeProductAsync(int productId, int? ownerUserId, CancellationToken cancellationToken)
    {
        var product = await db.Products.AsNoTracking().Where(p => p.Id == productId)
            .Select(p => new { p.Id, p.Name, p.Merchant.OwnerUserId }).SingleOrDefaultAsync(cancellationToken)
            ?? throw new KeyNotFoundException("Product was not found.");
        if (ownerUserId.HasValue && product.OwnerUserId != ownerUserId.Value)
            throw new UnauthorizedAccessException("You do not own this product.");

        var comments = await db.Comments.AsNoTracking()
            .Where(c => !c.IsDeleted && db.PostProductTags.Any(tag => tag.PostId == c.PostId && tag.ProductId == productId))
            .Select(c => c.Content).ToListAsync(cancellationToken);

        var feedbacks = await db.AiFeedback.AsNoTracking().Where(f => f.Item != null && f.Item.ProductId == productId)
            .Select(f => new TrendFeedback(f.Comment, f.Rating, f.IsLiked)).ToListAsync(cancellationToken);

        var aiEvents = await db.AiRecommendationEvents.AsNoTracking().Where(e => e.Item != null && e.Item.ProductId == productId)
            .GroupBy(e => e.EventType).Select(g => new { Type = g.Key, Count = g.LongCount() }).ToListAsync(cancellationToken);
        var impressions = await db.CampaignImpressions.AsNoTracking().LongCountAsync(i => i.ProductId == productId, cancellationToken);
        var clicks = await db.CampaignClicks.AsNoTracking().LongCountAsync(i => i.ProductId == productId, cancellationToken);
        var saves = aiEvents.Where(e => e.Type == "save").Sum(e => e.Count);
        impressions += aiEvents.Where(e => e.Type == "impression").Sum(e => e.Count);
        clicks += aiEvents.Where(e => e.Type == "click").Sum(e => e.Count);

        using var response = await httpClient.PostAsJsonAsync("api/v1/ai/analyze-product-trends", new
        {
            productId, productName = product.Name, comments,
            aiFeedbacks = feedbacks.Select(f => new { comment = f.Comment, rating = f.Rating, isLiked = f.IsLiked }),
            metrics = new { impressions, clicks, saves }
        }, cancellationToken);
        if (!response.IsSuccessStatusCode)
        {
            logger.LogWarning("AI sentiment endpoint returned {StatusCode} for product {ProductId}.", response.StatusCode, productId);
            throw new HttpRequestException("The AI sentiment service could not analyze the product.", null, response.StatusCode);
        }

        var result = await response.Content.ReadFromJsonAsync<TrendInferenceResponse>(cancellationToken: cancellationToken)
            ?? throw new InvalidOperationException("AI sentiment response was empty.");
        var now = DateTime.UtcNow;
        var analysis = await db.ProductTrendAnalyses.SingleOrDefaultAsync(x => x.ProductId == productId, cancellationToken);
        if (analysis is null)
        {
            analysis = new ProductTrendAnalysis { ProductId = productId };
            db.ProductTrendAnalyses.Add(analysis);
        }
        analysis.SentimentStatus = result.SentimentStatus;
        analysis.PositivePercentage = result.PositivePercentage;
        analysis.NegativePercentage = result.NegativePercentage;
        analysis.HotnessScore = result.HotnessScore;
        analysis.IsHotProduct = result.IsHotProduct;
        analysis.SentimentModifier = result.SentimentModifier;
        analysis.ActionRecommendation = result.ActionRecommendation;
        analysis.AnalyzedCommentCount = result.AnalyzedCommentCount;
        analysis.LastAnalyzedAt = now;
        await db.SaveChangesAsync(cancellationToken);
        return Map(analysis, product.Name);
    }

    public async Task<ProductTrendBatchResponse> AnalyzeAllProductsAsync(CancellationToken cancellationToken)
    {
        var products = await db.Products.AsNoTracking().Where(p => p.Status == "active").Select(p => p.Id).ToListAsync(cancellationToken);
        var results = new List<ProductTrendAnalysisResult>(products.Count);
        foreach (var id in products)
        {
            cancellationToken.ThrowIfCancellationRequested();
            results.Add(await AnalyzeProductAsync(id, null, cancellationToken));
        }
        return new(results.Count, results);
    }

    public async Task<ProductTrendSummaryResponse> GetSummaryAsync(CancellationToken cancellationToken)
    {
        var items = await db.ProductTrendAnalyses.AsNoTracking().Include(x => x.Product).ToListAsync(cancellationToken);
        return new(items.Where(x => x.IsHotProduct).OrderByDescending(x => x.HotnessScore).Take(10).Select(x => Map(x, x.Product.Name)).ToArray(),
            items.Where(x => x.SentimentStatus == "Negative").OrderByDescending(x => x.NegativePercentage).Take(10).Select(x => Map(x, x.Product.Name)).ToArray(),
            items.Count);
    }

    public async Task<IReadOnlyList<ProductTrendAnalysisResult>> GetMerchantProductsAsync(int ownerUserId, CancellationToken cancellationToken)
    {
        return await db.ProductTrendAnalyses.AsNoTracking().Where(x => x.Product.Merchant.OwnerUserId == ownerUserId)
            .OrderByDescending(x => x.HotnessScore).Select(x => new ProductTrendAnalysisResult(x.ProductId, x.Product.Name, x.SentimentStatus,
                x.PositivePercentage, x.NegativePercentage, x.HotnessScore, x.IsHotProduct, x.SentimentModifier,
                x.ActionRecommendation, x.AnalyzedCommentCount, x.LastAnalyzedAt)).ToListAsync(cancellationToken);
    }

    public async Task<ProductTrendPage> SearchAnalysesAsync(string? search, decimal? minNegative, int page, int pageSize, CancellationToken cancellationToken)
    {
        var query = db.ProductTrendAnalyses.AsNoTracking();
        if (!string.IsNullOrWhiteSpace(search))
        {
            var keyword = search.Trim();
            query = query.Where(item => item.Product.Name.Contains(keyword));
        }
        if (minNegative.HasValue)
            query = query.Where(item => item.NegativePercentage >= minNegative.Value);

        var total = await query.CountAsync(cancellationToken);
        var items = await query.OrderByDescending(item => item.NegativePercentage).ThenBy(item => item.ProductId)
            .Skip((page - 1) * pageSize).Take(pageSize)
            .Select(item => new ProductTrendAnalysisResult(item.ProductId, item.Product.Name, item.SentimentStatus,
                item.PositivePercentage, item.NegativePercentage, item.HotnessScore, item.IsHotProduct, item.SentimentModifier,
                item.ActionRecommendation, item.AnalyzedCommentCount, item.LastAnalyzedAt))
            .ToListAsync(cancellationToken);
        return new(items, total);
    }

    public async Task<IReadOnlyDictionary<int, ProductTrendRankingData>> GetRankingDataAsync(IReadOnlyCollection<int> productIds, CancellationToken cancellationToken)
    {
        if (productIds.Count == 0) return new Dictionary<int, ProductTrendRankingData>();
        var now = DateTime.UtcNow;
        var rows = await db.Products.AsNoTracking().Where(x => productIds.Contains(x.Id)).Select(product => new
        {
            product.Id,
            Analysis = db.ProductTrendAnalyses.Where(x => x.ProductId == product.Id)
                .Select(x => new { x.HotnessScore, x.NegativePercentage, x.SentimentModifier, x.IsHotProduct, x.SentimentStatus }).FirstOrDefault(),
            ActiveCampaign = db.CampaignProducts.Where(cp => cp.ProductId == product.Id &&
                cp.Campaign.Status == "active" && cp.Campaign.StartAt <= now && cp.Campaign.EndAt >= now)
                .Select(cp => new { cp.Campaign.Id, cp.Campaign.BoostTier })
                .OrderByDescending(campaign => campaign.BoostTier == "Premium" ? 3 : campaign.BoostTier == "Pro" ? 2 : campaign.BoostTier == "Standard" ? 1 : 0)
                .FirstOrDefault()
        }).ToListAsync(cancellationToken);
        return rows.ToDictionary(x => x.Id, x => new ProductTrendRankingData(
            x.Id, x.Analysis?.HotnessScore ?? 0m, x.Analysis?.NegativePercentage ?? 0m,
            x.Analysis?.SentimentModifier ?? 0m, x.Analysis?.IsHotProduct ?? false,
            x.Analysis?.SentimentStatus ?? "Neutral", x.ActiveCampaign?.Id, x.ActiveCampaign?.BoostTier));
    }

    private static ProductTrendAnalysisResult Map(ProductTrendAnalysis x, string name) => new(x.ProductId, name, x.SentimentStatus,
        x.PositivePercentage, x.NegativePercentage, x.HotnessScore, x.IsHotProduct, x.SentimentModifier,
        x.ActionRecommendation, x.AnalyzedCommentCount, x.LastAnalyzedAt);

    private sealed record TrendFeedback(string? Comment, int Rating, bool? IsLiked);

    private sealed class TrendInferenceResponse
    {
        [JsonPropertyName("sentimentStatus")] public string SentimentStatus { get; init; } = "Neutral";
        [JsonPropertyName("positivePercentage")] public decimal PositivePercentage { get; init; }
        [JsonPropertyName("negativePercentage")] public decimal NegativePercentage { get; init; }
        [JsonPropertyName("hotnessScore")] public decimal HotnessScore { get; init; }
        [JsonPropertyName("isHotProduct")] public bool IsHotProduct { get; init; }
        [JsonPropertyName("sentimentModifier")] public decimal SentimentModifier { get; init; }
        [JsonPropertyName("actionRecommendation")] public string ActionRecommendation { get; init; } = "";
        [JsonPropertyName("analyzedCommentCount")] public int AnalyzedCommentCount { get; init; }
    }
}
