using FashionAI.API.History;
using Microsoft.Data.SqlClient;
using FashionAI.API.Common;

namespace FashionAI.API.Feedback;

public static class AiFeedbackEndpoints
{
    public static IEndpointRouteBuilder MapAiFeedback(this IEndpointRouteBuilder endpoints)
    {
        // 1. Recommendation Feedback Group
        var feedbackGroup = endpoints.MapGroup("/api/v1/recommendations/feedback");
        feedbackGroup.AddEndpointFilter<ApiResponseEndpointFilter>();

        feedbackGroup.MapPost("/", SubmitFeedbackAsync)
            .WithName("SubmitRecommendationFeedback")
            .WithSummary("Submit 1-5 star rating and optional comment for a recommendation run or specific item.")
            .WithDescription("Requires authenticated user identity. Upserts if user already rated this item/run.");

        feedbackGroup.MapGet("/", GetUserFeedbacksAsync)
            .WithName("GetUserRecommendationFeedbacks")
            .WithSummary("Get authenticated user's feedback history with optional run_id filter and pagination.")
            .WithDescription("Requires authenticated user identity. Users can only access their own feedback.");

        feedbackGroup.MapGet("/{id:int}", GetFeedbackDetailAsync)
            .WithName("GetRecommendationFeedbackDetail")
            .WithSummary("Get detail of a specific feedback record.")
            .WithDescription("Requires authenticated user identity. Returns 404 if not found or unauthorized.");

        feedbackGroup.MapPut("/{id:int}", UpdateFeedbackAsync)
            .WithName("UpdateRecommendationFeedback")
            .WithSummary("Update rating or comment of a feedback record.")
            .WithDescription("Requires authenticated user identity. Returns 404 if not found or unauthorized.");

        feedbackGroup.MapPatch("/{id:int}", UpdateFeedbackAsync)
            .WithName("PatchRecommendationFeedback")
            .WithSummary("Partially update rating or comment of a feedback record.")
            .WithDescription("Requires authenticated user identity. Returns 404 if not found or unauthorized.");

        feedbackGroup.MapDelete("/{id:int}", DeleteFeedbackAsync)
            .WithName("DeleteRecommendationFeedback")
            .WithSummary("Delete a feedback record.")
            .WithDescription("Requires authenticated user identity. Returns 404 if not found or unauthorized.");

        // 2. Recommendation Events Group
        var eventsGroup = endpoints.MapGroup("/api/v1/recommendations/events");
        eventsGroup.AddEndpointFilter<ApiResponseEndpointFilter>();

        eventsGroup.MapPost("/", RecordEventAsync)
            .WithName("RecordRecommendationEvent")
            .WithSummary("Record recommendation telemetry event (impression, click, save, dismiss, purchase).")
            .WithDescription("Supports authenticated or guest user sessions. Used for model retraining datasets.");

        eventsGroup.MapPost("/batch", RecordBatchEventsAsync)
            .WithName("RecordBatchRecommendationEvents")
            .WithSummary("Record multiple recommendation telemetry events in a single batch.")
            .WithDescription("Supports authenticated or guest user sessions.");

        return endpoints;
    }

    private static async Task<IResult> SubmitFeedbackAsync(
        SubmitAiFeedbackRequest request,
        HttpContext httpContext,
        IAiFeedbackService feedbackService,
        ILogger<AiFeedbackService> logger,
        CancellationToken cancellationToken)
    {
        var userId = AiHistoryEndpoints.GetAuthenticatedUserId(httpContext);
        if (userId is null)
        {
            return TypedResults.Unauthorized();
        }

        try
        {
            var result = await feedbackService.SubmitFeedbackAsync(userId.Value, request, cancellationToken);
            return TypedResults.Created($"/api/v1/recommendations/feedback/{result.Id}", result);
        }
        catch (ArgumentOutOfRangeException ex)
        {
            return TypedResults.Problem(
                statusCode: StatusCodes.Status400BadRequest,
                title: "invalid_rating_range",
                detail: ex.Message);
        }
        catch (ArgumentException ex)
        {
            return TypedResults.Problem(
                statusCode: StatusCodes.Status400BadRequest,
                title: "invalid_feedback_data",
                detail: ex.Message);
        }
        catch (KeyNotFoundException ex)
        {
            return TypedResults.NotFound(new { message = ex.Message });
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        {
            logger.LogError(ex, "Database failure while submitting feedback for user {UserId}.", userId);
            return TypedResults.Problem(
                statusCode: StatusCodes.Status503ServiceUnavailable,
                title: "feedback_storage_unavailable",
                detail: "Unable to submit feedback to database. Please try again later.");
        }
    }

    private static async Task<IResult> GetUserFeedbacksAsync(
        HttpContext httpContext,
        IAiFeedbackService feedbackService,
        ILogger<AiFeedbackService> logger,
        CancellationToken cancellationToken,
        int? run_id = null,
        int page = 1,
        int page_size = 20)
    {
        var userId = AiHistoryEndpoints.GetAuthenticatedUserId(httpContext);
        if (userId is null)
        {
            return TypedResults.Unauthorized();
        }

        try
        {
            var result = await feedbackService.GetUserFeedbackAsync(userId.Value, run_id, page, page_size, cancellationToken);
            return TypedResults.Ok(result);
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        {
            logger.LogError(ex, "Database failure while reading feedback for user {UserId}.", userId);
            return TypedResults.Problem(
                statusCode: StatusCodes.Status503ServiceUnavailable,
                title: "feedback_storage_unavailable",
                detail: "Unable to read feedback from database. Please try again later.");
        }
    }

    private static async Task<IResult> GetFeedbackDetailAsync(
        int id,
        HttpContext httpContext,
        IAiFeedbackService feedbackService,
        ILogger<AiFeedbackService> logger,
        CancellationToken cancellationToken)
    {
        var userId = AiHistoryEndpoints.GetAuthenticatedUserId(httpContext);
        if (userId is null)
        {
            return TypedResults.Unauthorized();
        }

        try
        {
            var result = await feedbackService.GetFeedbackDetailAsync(userId.Value, id, cancellationToken);
            if (result is null)
            {
                return TypedResults.NotFound(new { message = $"Feedback with ID {id} not found." });
            }

            return TypedResults.Ok(result);
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        {
            logger.LogError(ex, "Database failure while reading feedback detail {Id} for user {UserId}.", id, userId);
            return TypedResults.Problem(
                statusCode: StatusCodes.Status503ServiceUnavailable,
                title: "feedback_storage_unavailable",
                detail: "Unable to read feedback detail from database. Please try again later.");
        }
    }

    private static async Task<IResult> UpdateFeedbackAsync(
        int id,
        UpdateAiFeedbackRequest request,
        HttpContext httpContext,
        IAiFeedbackService feedbackService,
        ILogger<AiFeedbackService> logger,
        CancellationToken cancellationToken)
    {
        var userId = AiHistoryEndpoints.GetAuthenticatedUserId(httpContext);
        if (userId is null)
        {
            return TypedResults.Unauthorized();
        }

        try
        {
            var result = await feedbackService.UpdateFeedbackAsync(userId.Value, id, request, cancellationToken);
            if (result is null)
            {
                return TypedResults.NotFound(new { message = $"Feedback with ID {id} not found." });
            }

            return TypedResults.Ok(result);
        }
        catch (ArgumentOutOfRangeException ex)
        {
            return TypedResults.Problem(
                statusCode: StatusCodes.Status400BadRequest,
                title: "invalid_rating_range",
                detail: ex.Message);
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        {
            logger.LogError(ex, "Database failure while updating feedback {Id} for user {UserId}.", id, userId);
            return TypedResults.Problem(
                statusCode: StatusCodes.Status503ServiceUnavailable,
                title: "feedback_storage_unavailable",
                detail: "Unable to update feedback in database. Please try again later.");
        }
    }

    private static async Task<IResult> DeleteFeedbackAsync(
        int id,
        HttpContext httpContext,
        IAiFeedbackService feedbackService,
        ILogger<AiFeedbackService> logger,
        CancellationToken cancellationToken)
    {
        var userId = AiHistoryEndpoints.GetAuthenticatedUserId(httpContext);
        if (userId is null)
        {
            return TypedResults.Unauthorized();
        }

        try
        {
            var deleted = await feedbackService.DeleteFeedbackAsync(userId.Value, id, cancellationToken);
            if (!deleted)
            {
                return TypedResults.NotFound(new { message = $"Feedback with ID {id} not found." });
            }

            return TypedResults.NoContent();
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        {
            logger.LogError(ex, "Database failure while deleting feedback {Id} for user {UserId}.", id, userId);
            return TypedResults.Problem(
                statusCode: StatusCodes.Status503ServiceUnavailable,
                title: "feedback_storage_unavailable",
                detail: "Unable to delete feedback from database. Please try again later.");
        }
    }

    private static async Task<IResult> RecordEventAsync(
        RecordRecommendationEventRequest request,
        HttpContext httpContext,
        IAiFeedbackService feedbackService,
        ILogger<AiFeedbackService> logger,
        CancellationToken cancellationToken)
    {
        var userId = AiHistoryEndpoints.GetAuthenticatedUserId(httpContext);

        try
        {
            var result = await feedbackService.RecordEventAsync(userId, request, cancellationToken);
            return TypedResults.Created($"/api/v1/recommendations/events/{result.Id}", result);
        }
        catch (ArgumentException ex)
        {
            return TypedResults.Problem(
                statusCode: StatusCodes.Status400BadRequest,
                title: "invalid_event_data",
                detail: ex.Message);
        }
        catch (KeyNotFoundException ex)
        {
            return TypedResults.NotFound(new { message = ex.Message });
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        {
            logger.LogError(ex, "Database failure while recording recommendation event.");
            return TypedResults.Problem(
                statusCode: StatusCodes.Status503ServiceUnavailable,
                title: "event_storage_unavailable",
                detail: "Unable to record recommendation event to database. Please try again later.");
        }
    }

    private static async Task<IResult> RecordBatchEventsAsync(
        BatchRecordRecommendationEventsRequest request,
        HttpContext httpContext,
        IAiFeedbackService feedbackService,
        ILogger<AiFeedbackService> logger,
        CancellationToken cancellationToken)
    {
        var userId = AiHistoryEndpoints.GetAuthenticatedUserId(httpContext);

        try
        {
            var result = await feedbackService.RecordBatchEventsAsync(userId, request, cancellationToken);
            return TypedResults.Ok(result);
        }
        catch (ArgumentException ex)
        {
            return TypedResults.Problem(
                statusCode: StatusCodes.Status400BadRequest,
                title: "invalid_event_data",
                detail: ex.Message);
        }
        catch (KeyNotFoundException ex)
        {
            return TypedResults.NotFound(new { message = ex.Message });
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        {
            logger.LogError(ex, "Database failure while recording batch recommendation events.");
            return TypedResults.Problem(
                statusCode: StatusCodes.Status503ServiceUnavailable,
                title: "event_storage_unavailable",
                detail: "Unable to record batch recommendation events to database. Please try again later.");
        }
    }
}

