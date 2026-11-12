namespace FashionAI.Core.Contracts.Feedback;

public interface IAiFeedbackService
{
    Task<AiFeedbackDto> SubmitFeedbackAsync(
        int userId,
        SubmitAiFeedbackRequest request,
        CancellationToken cancellationToken = default);

    Task<AiFeedbackPageResponse> GetUserFeedbackAsync(
        int userId,
        int? runId = null,
        int page = 1,
        int pageSize = 20,
        CancellationToken cancellationToken = default);

    Task<AiFeedbackDto?> GetFeedbackDetailAsync(
        int userId,
        int feedbackId,
        CancellationToken cancellationToken = default);

    Task<AiFeedbackDto?> UpdateFeedbackAsync(
        int userId,
        int feedbackId,
        UpdateAiFeedbackRequest request,
        CancellationToken cancellationToken = default);

    Task<bool> DeleteFeedbackAsync(
        int userId,
        int feedbackId,
        CancellationToken cancellationToken = default);

    Task<RecommendationEventDto> RecordEventAsync(
        int? userId,
        RecordRecommendationEventRequest request,
        CancellationToken cancellationToken = default);

    Task<BatchEventResultDto> RecordBatchEventsAsync(
        int? userId,
        BatchRecordRecommendationEventsRequest request,
        CancellationToken cancellationToken = default);
}

