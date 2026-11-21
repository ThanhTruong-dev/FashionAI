namespace FashionAI.Core.Entities;

public sealed class ProductTrendAnalysis
{
    public int ProductId { get; set; }
    public string SentimentStatus { get; set; } = "Neutral";
    public decimal PositivePercentage { get; set; }
    public decimal NegativePercentage { get; set; }
    public decimal HotnessScore { get; set; }
    public bool IsHotProduct { get; set; }
    public decimal SentimentModifier { get; set; }
    public string ActionRecommendation { get; set; } = "Đang theo dõi thêm phản hồi";
    public int AnalyzedCommentCount { get; set; }
    public DateTime LastAnalyzedAt { get; set; } = DateTime.UtcNow;
    public Product Product { get; set; } = null!;
}
