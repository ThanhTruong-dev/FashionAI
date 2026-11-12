using FashionAI.Core.Contracts.Recommendation;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Services;

public sealed class RecommendationFeedbackRanking(AppDbContext db) : IRecommendationFeedbackRanking
{
    public async Task<AiRecommendationResponse> ApplyAsync(int userId, AiRecommendationResponse response, CancellationToken cancellationToken)
    {
        var ratings = await db.AiFeedback.AsNoTracking().Where(f => f.UserId == userId && f.ItemId != null)
            .OrderByDescending(f => f.UpdatedAt).ThenByDescending(f => f.Id)
            .Select(f => new { f.Rating, f.Item!.ProductId, f.Item.ExternalProductId, f.Item.ExternalProductCode, f.Item.ProductSnapshotJson,
                Marketplace = f.Item.ExternalProduct == null ? null : f.Item.ExternalProduct.Source })
            .ToListAsync(cancellationToken);
        var latest = ratings.GroupBy(f => f.ProductId.HasValue ? $"sql_server:{f.ProductId}" :
            f.ProductSnapshotJson != null ? $"csv:{f.ExternalProductCode}" : $"external:{f.Marketplace}:{f.ExternalProductCode}")
            .ToDictionary(g => g.Key, g => g.First().Rating);
        var applied = false;
        var ranked = response.Items.Select(item =>
        {
            if (!latest.TryGetValue(item.ProductKey, out var rating)) return item;
            applied = true;
            var adjustment = (rating - 3) * 3.0;
            var breakdown = item.ScoreBreakdown.ToDictionary(x => x.Key, x => x.Value);
            breakdown["personal_feedback_adjustment"] = adjustment;
            return item with { Score = item.Score + adjustment, ScoreBreakdown = breakdown,
                Reason = item.Reason + " Thứ hạng có điều chỉnh theo đánh giá trước của bạn cho sản phẩm này." };
        }).OrderByDescending(i => i.Score).ThenBy(i => i.Rank).Select((item, index) => item with { Rank = index + 1 }).ToList();
        return response with { Items = ranked, Warnings = applied ? response.Warnings.Append("personal_feedback_reranking_active").ToList() : response.Warnings };
    }
}
