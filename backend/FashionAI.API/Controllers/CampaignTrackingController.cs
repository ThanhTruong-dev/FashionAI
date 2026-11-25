using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Campaigns;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers;

[ApiController]
[Route("api/v1/campaigns")]
[AllowAnonymous]
public sealed class CampaignTrackingController(ICampaignService campaignService) : ControllerBase
{
    [HttpPost("track-click")]
    [ProducesResponseType(typeof(ApiResponse<TrackCampaignClickResponse>), StatusCodes.Status201Created)]
    [ProducesResponseType(StatusCodes.Status204NoContent)]
    [ProducesResponseType(typeof(ApiResponse<TrackCampaignClickResponse>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<TrackCampaignClickResponse>), StatusCodes.Status404NotFound)]
    public async Task<ActionResult<ApiResponse<TrackCampaignClickResponse>>> TrackClick(
        [FromBody] TrackCampaignClickRequest request,
        CancellationToken cancellationToken)
    {
        int? userId = AuthenticatedUserResolver.TryGetUserId(User, out var parsedUserId) ? parsedUserId : null;
        var result = await campaignService.TrackClickAsync(userId, request, cancellationToken);
        if (result is null)
        {
            if (request.CampaignId is > 0)
                return NotFound(ApiResponse<TrackCampaignClickResponse>.Fail("No eligible active campaign was found for this product."));
            return NoContent();
        }

        return StatusCode(StatusCodes.Status201Created,
            ApiResponse<TrackCampaignClickResponse>.Ok(result, "Sponsored product click tracked."));
    }

    [HttpPost("track-impression")]
    [ProducesResponseType(typeof(ApiResponse<TrackCampaignImpressionResponse>), StatusCodes.Status201Created)]
    [ProducesResponseType(StatusCodes.Status204NoContent)]
    [ProducesResponseType(typeof(ApiResponse<TrackCampaignImpressionResponse>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<TrackCampaignImpressionResponse>), StatusCodes.Status404NotFound)]
    public async Task<ActionResult<ApiResponse<TrackCampaignImpressionResponse>>> TrackImpression(
        [FromBody] TrackCampaignImpressionRequest request,
        CancellationToken cancellationToken)
    {
        int? userId = AuthenticatedUserResolver.TryGetUserId(User, out var parsedUserId) ? parsedUserId : null;
        var result = await campaignService.TrackImpressionAsync(userId, request, cancellationToken);
        if (result is null)
        {
            if (request.CampaignId is > 0)
                return NotFound(ApiResponse<TrackCampaignImpressionResponse>.Fail("No eligible active campaign was found for this product."));
            return NoContent();
        }

        return StatusCode(StatusCodes.Status201Created,
            ApiResponse<TrackCampaignImpressionResponse>.Ok(result, "Sponsored product impression tracked."));
    }
}
