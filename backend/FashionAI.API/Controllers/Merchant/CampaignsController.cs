using System.Security.Claims;
using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Campaigns;
using FashionAI.Core.DTOs.Vip;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers.Merchant;

public sealed class CreateCampaignPaymentRequest
{
    public Guid RequestId { get; init; }
}

[ApiController]
[Route("api/v1/campaigns")]
[Authorize(Roles = "Merchant")]
public sealed class CampaignsController(
    ICampaignService campaignService,
    ICampaignImageStorage imageStorage,
    IPaymentService paymentService) : ControllerBase
{
    [HttpPost("images")]
    [RequestSizeLimit(11 * 1024 * 1024)]
    public async Task<IActionResult> UploadImage([FromForm] IFormFile? file, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId)) return Unauthorized(ApiResponse<CampaignImageResponse>.Fail("Invalid user identity."));
        if (file is null || file.Length == 0 || file.Length > 10 * 1024 * 1024)
            return BadRequest(ApiResponse<CampaignImageResponse>.Fail("Chọn ảnh có kích thước từ 1 byte đến 10 MB."));
        try
        {
            await using var stream = file.OpenReadStream();
            var url = await imageStorage.SaveAsync(userId, stream, file.FileName, cancellationToken);
            return Ok(ApiResponse<CampaignImageResponse>.Ok(new CampaignImageResponse(url), "Ảnh đã được tải lên."));
        }
        catch (ArgumentException ex) { return BadRequest(ApiResponse<CampaignImageResponse>.Fail(ex.Message)); }
    }

    [HttpPost]
    [ProducesResponseType(typeof(ApiResponse<CampaignResponse>), StatusCodes.Status201Created)]
    [ProducesResponseType(typeof(ApiResponse<CampaignResponse>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<CampaignResponse>), StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(typeof(ApiResponse<CampaignResponse>), StatusCodes.Status403Forbidden)]
    [ProducesResponseType(typeof(ApiResponse<CampaignResponse>), StatusCodes.Status409Conflict)]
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
            if (result.IsConflict) return Conflict(response);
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

    [HttpPost("{campaignId:int}/payment")]
    [ProducesResponseType(typeof(ApiResponse<PaymentOrderDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<PaymentOrderDto>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<PaymentOrderDto>), StatusCodes.Status404NotFound)]
    [ProducesResponseType(typeof(ApiResponse<PaymentOrderDto>), StatusCodes.Status409Conflict)]
    public async Task<ActionResult<ApiResponse<PaymentOrderDto>>> CreatePayment(
        int campaignId,
        [FromBody] CreateCampaignPaymentRequest? request,
        CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
        {
            return Unauthorized(ApiResponse<PaymentOrderDto>.Fail(
                "The authenticated token does not contain a valid user ID.",
                ["Missing or invalid UserId claim."]));
        }

        var requestId = request is not null && request.RequestId != Guid.Empty
            ? request.RequestId
            : Guid.NewGuid();

        try
        {
            var order = await paymentService.CreateCampaignPaymentAsync(userId, campaignId, requestId, cancellationToken);
            return Ok(ApiResponse<PaymentOrderDto>.Ok(order, "Tạo đơn thanh toán chiến dịch thành công."));
        }
        catch (PaymentException ex)
        {
            return StatusCode(ex.StatusCode, ApiResponse<PaymentOrderDto>.Fail(ex.Message, [ex.Message]));
        }
    }
}
