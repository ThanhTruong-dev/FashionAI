using System.Text.Json.Serialization;

namespace FashionAI.Core.Contracts.ProductTrends;

public sealed record ProductTrendAnalysisResult(
    [property: JsonPropertyName("product_id")] int ProductId,
    [property: JsonPropertyName("product_name")] string ProductName,
    [property: JsonPropertyName("sentiment_status")] string SentimentStatus,
    [property: JsonPropertyName("positive_percentage")] decimal PositivePercentage,
    [property: JsonPropertyName("negative_percentage")] decimal NegativePercentage,
    [property: JsonPropertyName("hotness_score")] decimal HotnessScore,
    [property: JsonPropertyName("is_hot_product")] bool IsHotProduct,
    [property: JsonPropertyName("sentiment_modifier")] decimal SentimentModifier,
    [property: JsonPropertyName("action_recommendation")] string ActionRecommendation,
    [property: JsonPropertyName("analyzed_comment_count")] int AnalyzedCommentCount,
    [property: JsonPropertyName("last_analyzed_at")] DateTime LastAnalyzedAt);

public sealed record ProductTrendSummaryResponse(
    [property: JsonPropertyName("top_hot_products")] IReadOnlyList<ProductTrendAnalysisResult> TopHotProducts,
    [property: JsonPropertyName("negative_products")] IReadOnlyList<ProductTrendAnalysisResult> NegativeProducts,
    [property: JsonPropertyName("total_analyzed_products")] int TotalAnalyzedProducts);

public sealed record ProductTrendBatchResponse(
    [property: JsonPropertyName("analyzed_count")] int AnalyzedCount,
    [property: JsonPropertyName("items")] IReadOnlyList<ProductTrendAnalysisResult> Items);

public sealed record ProductTrendPage(IReadOnlyList<ProductTrendAnalysisResult> Items, int Total);

public sealed class QuickProductFeedbackRequest
{
    [JsonPropertyName("run_id")]
    public int RunId { get; set; }

    [JsonPropertyName("item_id")]
    public int? ItemId { get; set; }

    [JsonPropertyName("isLiked")]
    public bool? IsLiked { get; set; }

    [JsonPropertyName("rating")]
    public int? Rating { get; set; }

    [JsonPropertyName("comment")]
    public string? Comment { get; set; }
}

public sealed record ProductTrendRankingData(
    int ProductId,
    decimal HotnessScore,
    decimal NegativePercentage,
    decimal SentimentModifier,
    bool IsHotProduct,
    string SentimentStatus,
    int? ActiveCampaignId,
    string? ActiveCampaignBoostTier)
{
    public bool HasActiveCampaign => ActiveCampaignId.HasValue;
}

public interface IProductTrendService
{
    Task<ProductTrendAnalysisResult> AnalyzeProductAsync(int productId, int? ownerUserId, CancellationToken cancellationToken);
    Task<ProductTrendBatchResponse> AnalyzeAllProductsAsync(CancellationToken cancellationToken);
    Task<ProductTrendSummaryResponse> GetSummaryAsync(CancellationToken cancellationToken);
    Task<ProductTrendPage> SearchAnalysesAsync(string? search, decimal? minNegative, int page, int pageSize, CancellationToken cancellationToken);
    Task<IReadOnlyList<ProductTrendAnalysisResult>> GetMerchantProductsAsync(int ownerUserId, CancellationToken cancellationToken);
    Task<IReadOnlyDictionary<int, ProductTrendRankingData>> GetRankingDataAsync(IReadOnlyCollection<int> productIds, CancellationToken cancellationToken);
}
