using FashionAI.API.Authorization;
using FashionAI.Core.Common;
using FashionAI.Core.Contracts.Feedback;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Data.SqlClient;

namespace FashionAI.API.Controllers.User;

[ApiController]
[Authorize]
[Route("api/v1/recommendations")]
public sealed class AiFeedbackController(IAiFeedbackService feedbackService, ILogger<AiFeedbackController> logger) : ControllerBase
{
    [HttpPost("feedback/", Name = "SubmitRecommendationFeedback")]
    public async Task<IActionResult> Submit(SubmitAiFeedbackRequest request, CancellationToken cancellationToken)
    {
        var userId = AuthenticatedUserResolver.GetUserId(HttpContext);
        if (userId is null) return Unauthorized();
        try { return StatusCode(201, ApiResponse<object?>.Ok(await feedbackService.SubmitFeedbackAsync(userId.Value, request, cancellationToken))); }
        catch (ArgumentOutOfRangeException ex) { return StatusCode(400, Problem("invalid_rating_range", ex.Message)); }
        catch (ArgumentException ex) { return StatusCode(400, Problem("invalid_feedback_data", ex.Message)); }
        catch (KeyNotFoundException ex) { return NotFound(new { message = ex.Message }); }
        catch (Exception ex) when (ex is SqlException or TimeoutException) { logger.LogError(ex, "Feedback storage failure."); return StatusCode(503, Problem("feedback_storage_unavailable", "Unable to submit feedback to database. Please try again later.")); }
    }

    [HttpGet("feedback/", Name = "GetUserRecommendationFeedbacks")]
    public async Task<IActionResult> GetAll([FromQuery(Name = "run_id")] int? runId = null, [FromQuery] int page = 1, [FromQuery(Name = "page_size")] int pageSize = 20, CancellationToken cancellationToken = default)
    {
        var userId = AuthenticatedUserResolver.GetUserId(HttpContext);
        if (userId is null) return Unauthorized();
        try { return Ok(ApiResponse<object?>.Ok(await feedbackService.GetUserFeedbackAsync(userId.Value, runId, page, pageSize, cancellationToken))); }
        catch (Exception ex) when (ex is SqlException or TimeoutException) { logger.LogError(ex, "Feedback read failure."); return StatusCode(503, Problem("feedback_storage_unavailable", "Unable to read feedback from database. Please try again later.")); }
    }

    [HttpGet("feedback/{id:int}", Name = "GetRecommendationFeedbackDetail")]
    public async Task<IActionResult> Get(int id, CancellationToken cancellationToken)
    {
        var userId = AuthenticatedUserResolver.GetUserId(HttpContext);
        if (userId is null) return Unauthorized();
        try { var result = await feedbackService.GetFeedbackDetailAsync(userId.Value, id, cancellationToken); return result is null ? NotFound(new { message = $"Feedback with ID {id} not found." }) : Ok(ApiResponse<object?>.Ok(result)); }
        catch (Exception ex) when (ex is SqlException or TimeoutException) { logger.LogError(ex, "Feedback detail read failure."); return StatusCode(503, Problem("feedback_storage_unavailable", "Unable to read feedback detail from database. Please try again later.")); }
    }

    [HttpPut("feedback/{id:int}", Name = "UpdateRecommendationFeedback")]
    [HttpPatch("feedback/{id:int}", Name = "PatchRecommendationFeedback")]
    public async Task<IActionResult> Update(int id, UpdateAiFeedbackRequest request, CancellationToken cancellationToken)
    {
        var userId = AuthenticatedUserResolver.GetUserId(HttpContext);
        if (userId is null) return Unauthorized();
        try { var result = await feedbackService.UpdateFeedbackAsync(userId.Value, id, request, cancellationToken); return result is null ? NotFound(new { message = $"Feedback with ID {id} not found." }) : Ok(ApiResponse<object?>.Ok(result)); }
        catch (ArgumentOutOfRangeException ex) { return StatusCode(400, Problem("invalid_rating_range", ex.Message)); }
        catch (Exception ex) when (ex is SqlException or TimeoutException) { logger.LogError(ex, "Feedback update failure."); return StatusCode(503, Problem("feedback_storage_unavailable", "Unable to update feedback in database. Please try again later.")); }
    }

    [HttpDelete("feedback/{id:int}", Name = "DeleteRecommendationFeedback")]
    public async Task<IActionResult> Delete(int id, CancellationToken cancellationToken)
    {
        var userId = AuthenticatedUserResolver.GetUserId(HttpContext);
        if (userId is null) return Unauthorized();
        try { return await feedbackService.DeleteFeedbackAsync(userId.Value, id, cancellationToken) ? NoContent() : NotFound(new { message = $"Feedback with ID {id} not found." }); }
        catch (Exception ex) when (ex is SqlException or TimeoutException) { logger.LogError(ex, "Feedback delete failure."); return StatusCode(503, Problem("feedback_storage_unavailable", "Unable to delete feedback from database. Please try again later.")); }
    }

    [HttpPost("events/", Name = "RecordRecommendationEvent")]
    public async Task<IActionResult> RecordEvent(RecordRecommendationEventRequest request, CancellationToken cancellationToken)
    {
        var userId = AuthenticatedUserResolver.GetUserId(HttpContext);
        try { var result = await feedbackService.RecordEventAsync(userId, request, cancellationToken); return StatusCode(201, ApiResponse<object?>.Ok(result)); }
        catch (ArgumentException ex) { return StatusCode(400, Problem("invalid_event_data", ex.Message)); }
        catch (KeyNotFoundException ex) { return NotFound(new { message = ex.Message }); }
        catch (Exception ex) when (ex is SqlException or TimeoutException) { logger.LogError(ex, "Event storage failure."); return StatusCode(503, Problem("event_storage_unavailable", "Unable to record recommendation event to database. Please try again later.")); }
    }

    [HttpPost("events/batch", Name = "RecordBatchRecommendationEvents")]
    public async Task<IActionResult> RecordBatch(BatchRecordRecommendationEventsRequest request, CancellationToken cancellationToken)
    {
        var userId = AuthenticatedUserResolver.GetUserId(HttpContext);
        try { return Ok(ApiResponse<object?>.Ok(await feedbackService.RecordBatchEventsAsync(userId, request, cancellationToken))); }
        catch (ArgumentException ex) { return StatusCode(400, Problem("invalid_event_data", ex.Message)); }
        catch (KeyNotFoundException ex) { return NotFound(new { message = ex.Message }); }
        catch (Exception ex) when (ex is SqlException or TimeoutException) { logger.LogError(ex, "Batch event storage failure."); return StatusCode(503, Problem("event_storage_unavailable", "Unable to record batch recommendation events to database. Please try again later.")); }
    }

    private static ProblemDetails Problem(string title, string detail) => new() { Title = title, Detail = detail };
}
