using System.Security.Claims;
using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Campaigns;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers;

[ApiController]
[Route("api/v1/campaigns")]
[Authorize(Roles = "Merchant")]
public sealed class CampaignsController(ICampaignService campaignService) : ControllerBase
{
    [HttpPost]
    [ProducesResponseType(typeof(ApiResponse<CampaignResponse>), StatusCodes.Status201Created)]
    [ProducesResponseType(typeof(ApiResponse<CampaignResponse>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<CampaignResponse>), StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(typeof(ApiResponse<CampaignResponse>), StatusCodes.Status403Forbidden)]
    public async Task<ActionResult<ApiResponse<CampaignResponse>>> Create(
        [FromBody] CreateCampaignRequest request,
        CancellationToken cancellationToken)
    {
        // JWT validation resolves the public GUID to a trusted numeric database ID.
        var userIdValue = User.FindFirst("user_id")?.Value
            ?? User.FindFirst("UserId")?.Value
            ?? User.FindFirst(ClaimTypes.NameIdentifier)?.Value;
        if (!int.TryParse(userIdValue, out var userId) || userId <= 0)
        {
            return Unauthorized(ApiResponse<CampaignResponse>.Fail(
                "The authenticated token does not contain a valid user ID.",
                ["Missing or invalid UserId claim."]));
        }

        var result = await campaignService.CreateAsync(userId, request, cancellationToken);
        if (!result.IsSuccess)
        {
            var response = ApiResponse<CampaignResponse>.Fail(result.Error ?? "Campaign creation failed.", [result.Error ?? "Campaign creation failed."]);
            return result.IsForbidden ? StatusCode(StatusCodes.Status403Forbidden, response) : BadRequest(response);
        }

        return StatusCode(StatusCodes.Status201Created,
            ApiResponse<CampaignResponse>.Ok(result.Campaign!, "Campaign created successfully."));
    }
}
