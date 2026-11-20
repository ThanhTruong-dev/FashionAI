using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Campaigns;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers;

[ApiController]
[Route("api/v1/campaigns")]
[Authorize]
public sealed class CampaignTrackingController(ICampaignService campaignService) : ControllerBase
{
    [HttpPost("track-click")]
    [ProducesResponseType(typeof(ApiResponse<TrackCampaignClickResponse>), StatusCodes.Status201Created)]
    [ProducesResponseType(typeof(ApiResponse<TrackCampaignClickResponse>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<TrackCampaignClickResponse>), StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(typeof(ApiResponse<TrackCampaignClickResponse>), StatusCodes.Status404NotFound)]
    public async Task<ActionResult<ApiResponse<TrackCampaignClickResponse>>> TrackClick(
        [FromBody] TrackCampaignClickRequest request,
        CancellationToken cancellationToken)
    {
        int? userId = AuthenticatedUserResolver.TryGetUserId(User, out var parsedUserId) ? parsedUserId : null;
        var result = await campaignService.TrackClickAsync(userId, request, cancellationToken);
        if (result is null)
            return NotFound(ApiResponse<TrackCampaignClickResponse>.Fail("No eligible active campaign was found for this product."));

        return StatusCode(StatusCodes.Status201Created,
            ApiResponse<TrackCampaignClickResponse>.Ok(result, "Sponsored product click tracked."));
    }
}
