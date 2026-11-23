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
public sealed class AiHistoryController(
    IAiHistoryService historyService,
    ILogger<AiHistoryController> logger,
    IWebHostEnvironment environment) : ControllerBase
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

    [HttpGet("/api/v1/recommendations/history/{id:int}/image", Name = "GetRecommendationHistoryImage")]
    public async Task<IActionResult> GetImage(int id, CancellationToken cancellationToken)
    {
        var userId = AuthenticatedUserResolver.GetUserId(HttpContext);
        if (userId is null) return Unauthorized();

        try
        {
            var imagePath = await historyService.GetHistoryImagePathAsync(userId.Value, id, cancellationToken);
            if (imagePath is not { Length: > 0 }) return NotFound();

            var parts = imagePath.Replace('\\', '/').Split('/');
            if (parts.Length != 4 || parts[0] != "uploads" || parts[1] != "analyses" ||
                !int.TryParse(parts[2], out var imageOwnerId) || imageOwnerId != userId.Value)
                return NotFound();

            var extension = Path.GetExtension(parts[3]).ToLowerInvariant();
            if (extension is not (".jpg" or ".jpeg" or ".png" or ".webp") ||
                !Guid.TryParseExact(Path.GetFileNameWithoutExtension(parts[3]), "N", out _))
                return NotFound();

            var ownerDirectory = Path.GetFullPath(Path.Combine(
                environment.ContentRootPath, "uploads", "analyses", userId.Value.ToString()));
            var fullPath = Path.GetFullPath(Path.Combine(ownerDirectory, parts[3]));
            if (!string.Equals(Path.GetDirectoryName(fullPath), ownerDirectory, StringComparison.OrdinalIgnoreCase) ||
                !System.IO.File.Exists(fullPath))
                return NotFound();

            Response.Headers["Cache-Control"] = "no-store";
            var contentType = extension switch
            {
                ".png" => "image/png",
                ".webp" => "image/webp",
                _ => "image/jpeg"
            };
            return PhysicalFile(fullPath, contentType);
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        {
            logger.LogError(ex, "Failed to read analysis image for history {Id} and user {UserId}.", id, userId);
            return StatusCode(503, Problem("history_unavailable", "Unable to read the requested analysis image."));
        }
    }

    private static ProblemDetails Problem(string title, string detail) => new() { Title = title, Detail = detail };
}
