using System.Security.Claims;
using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Campaigns;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers.Merchant;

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
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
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

    [HttpGet]
    [ProducesResponseType(typeof(ApiResponse<IReadOnlyList<CampaignResponse>>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<IReadOnlyList<CampaignResponse>>), StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(typeof(ApiResponse<IReadOnlyList<CampaignResponse>>), StatusCodes.Status403Forbidden)]
    public async Task<ActionResult<ApiResponse<IReadOnlyList<CampaignResponse>>>> GetMyCampaigns(
        CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
        {
            return Unauthorized(ApiResponse<IReadOnlyList<CampaignResponse>>.Fail(
                "The authenticated token does not contain a valid user ID.",
                ["Missing or invalid UserId claim."]));
        }

        var campaigns = await campaignService.GetMerchantCampaignsAsync(userId, cancellationToken);
        return Ok(ApiResponse<IReadOnlyList<CampaignResponse>>.Ok(campaigns, "Merchant campaigns loaded successfully."));
    }

    [HttpGet("{campaignId:int}")]
    [ProducesResponseType(typeof(ApiResponse<CampaignResponse>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<CampaignResponse>), StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(typeof(ApiResponse<CampaignResponse>), StatusCodes.Status403Forbidden)]
    [ProducesResponseType(typeof(ApiResponse<CampaignResponse>), StatusCodes.Status404NotFound)]
    public async Task<ActionResult<ApiResponse<CampaignResponse>>> GetById(
        int campaignId,
        CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
        {
            return Unauthorized(ApiResponse<CampaignResponse>.Fail(
                "The authenticated token does not contain a valid user ID.",
                ["Missing or invalid UserId claim."]));
        }

        var campaign = await campaignService.GetCampaignByIdAsync(userId, campaignId, cancellationToken);
        if (campaign is null)
        {
            return NotFound(ApiResponse<CampaignResponse>.Fail(
                "Campaign not found or access denied.",
                ["The requested campaign does not exist or does not belong to this merchant."]));
        }

        return Ok(ApiResponse<CampaignResponse>.Ok(campaign, "Campaign loaded successfully."));
    }
}
