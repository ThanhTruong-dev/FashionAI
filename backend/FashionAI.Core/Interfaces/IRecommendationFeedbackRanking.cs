using FashionAI.Core.Contracts.Recommendation;

namespace FashionAI.Core.Interfaces;

public interface IRecommendationFeedbackRanking
{
    Task<AiRecommendationResponse> ApplyAsync(int userId, AiRecommendationResponse response, CancellationToken cancellationToken);
}
