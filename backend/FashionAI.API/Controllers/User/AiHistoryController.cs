using FashionAI.API.Authorization;
using FashionAI.Core.Common;
using FashionAI.Core.Contracts.History;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Data.SqlClient;

namespace FashionAI.API.Controllers.User;

[ApiController]
[Authorize]
[Route("api/v1/recommendations/history")]
public sealed class AiHistoryController(IAiHistoryService historyService, ILogger<AiHistoryController> logger) : ControllerBase
{
    [HttpGet("/api/v1/recommendations/history/", Name = "GetUserRecommendationHistory")]
    public async Task<IActionResult> GetHistory(
        [FromQuery] int page = 1,
        [FromQuery(Name = "page_size")] int pageSize = 20,
        CancellationToken cancellationToken = default)
    {
        var userId = AuthenticatedUserResolver.GetUserId(HttpContext);
        if (userId is null) return Unauthorized();
        if (page < 1) page = 1;
        if (pageSize is < 1 or > 100) pageSize = 20;
        try { return Ok(ApiResponse<object?>.Ok(await historyService.GetUserHistoryAsync(userId.Value, page, pageSize, cancellationToken))); }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        { logger.LogError(ex, "Failed to read history for user {UserId}.", userId); return StatusCode(503, Problem("history_unavailable", "Unable to read recommendation history from database. Please try again later.")); }
    }

    [HttpGet("/api/v1/recommendations/history/{id:int}", Name = "GetRecommendationHistoryDetail")]
    public async Task<IActionResult> GetDetail(int id, CancellationToken cancellationToken)
    {
        var userId = AuthenticatedUserResolver.GetUserId(HttpContext);
        if (userId is null) return Unauthorized();
        try
        {
            var detail = await historyService.GetHistoryDetailAsync(userId.Value, id, cancellationToken);
            return detail is null ? NotFound(new { message = $"Recommendation history with ID {id} not found." }) : Ok(ApiResponse<object?>.Ok(detail));
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        { logger.LogError(ex, "Failed to read history detail {Id} for user {UserId}.", id, userId); return StatusCode(503, Problem("history_unavailable", "Unable to read recommendation history detail from database. Please try again later.")); }
    }

    private static ProblemDetails Problem(string title, string detail) => new() { Title = title, Detail = detail };
}
