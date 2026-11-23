using FashionAI.API.Authorization;
using FashionAI.Core.Contracts.Feedback;
using FashionAI.Core.DTOs;
using FashionAI.Core.Interfaces;
using FashionAI.Core.Contracts.ProductTrends;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers.User;

[ApiController]
[Authorize]
[Route("api/v1/ai/recommendations/feedback")]
public sealed class QuickProductFeedbackController(IAiFeedbackService feedbackService) : ControllerBase
{
    [HttpPost]
    public async Task<IActionResult> Submit([FromBody] QuickProductFeedbackRequest request, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(ApiResponse<object>.Fail("Invalid user identity."));
        if (request.RunId <= 0 || (request.ItemId.HasValue && request.ItemId.Value <= 0))
            return BadRequest(ApiResponse<object>.Fail("A valid recommendation run and item are required."));
        try
        {
            var isLiked = request.IsLiked ?? ((request.Rating ?? 5) >= 4);
            var result = await feedbackService.SubmitFeedbackAsync(userId, new SubmitAiFeedbackRequest
            {
                RunId = request.RunId,
                ItemId = request.ItemId,
                IsLiked = isLiked,
                Rating = isLiked ? 5 : 1,
                Comment = request.Comment
            }, cancellationToken);
            return StatusCode(StatusCodes.Status201Created, ApiResponse<AiFeedbackDto>.Ok(result, "Product feedback saved."));
        }
        catch (ArgumentException ex) { return BadRequest(ApiResponse<object>.Fail(ex.Message)); }
        catch (KeyNotFoundException ex) { return NotFound(ApiResponse<object>.Fail(ex.Message)); }
    }
}
