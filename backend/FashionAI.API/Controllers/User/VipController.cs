using FashionAI.API.Authorization;
using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Vip;
using FashionAI.Core.Interfaces;
using System.Data.Common;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.API.Controllers.User;

[ApiController]
[Route("api/v1/vip")]
public sealed class VipController(IVipService vipService, ILogger<VipController> logger) : ControllerBase
{
    [HttpGet("plans")]
    [AllowAnonymous]
    [ProducesResponseType(typeof(ApiResponse<IReadOnlyList<VipPlanDto>>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetPlans(CancellationToken cancellationToken)
    {
        var plans = await vipService.GetPlansAsync(cancellationToken);
        return Ok(ApiResponse<IReadOnlyList<VipPlanDto>>.Ok(plans, "VIP plans loaded."));
    }

    [HttpGet("my-quota")]
    [Authorize]
    [ProducesResponseType(typeof(ApiResponse<UserAiQuotaDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<UserAiQuotaDto>), StatusCodes.Status401Unauthorized)]
    public async Task<IActionResult> GetMyQuota(CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(ApiResponse<UserAiQuotaDto>.Fail("Invalid user identity."));

        try
        {
            var quota = await vipService.GetUserQuotaAsync(userId, cancellationToken);
            return Ok(ApiResponse<UserAiQuotaDto>.Ok(quota, "User AI quota loaded."));
        }
        catch (Exception exception) when (exception is DbException or DbUpdateException or TimeoutException)
        {
            logger.LogError(exception, "Failed to load AI quota for user {UserId}.", userId);
            return StatusCode(StatusCodes.Status503ServiceUnavailable,
                ApiResponse<UserAiQuotaDto>.Fail("Không thể đọc số lượt AI lúc này. Vui lòng thử lại sau."));
        }
    }

    [HttpPost("confirm-demo-payment")]
    [Authorize]
    [ProducesResponseType(typeof(ApiResponse<ConfirmDemoPaymentResponse>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<ConfirmDemoPaymentResponse>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<ConfirmDemoPaymentResponse>), StatusCodes.Status401Unauthorized)]
    public async Task<IActionResult> ConfirmDemoPayment(
        [FromBody] ConfirmDemoPaymentRequest request,
        CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(ApiResponse<ConfirmDemoPaymentResponse>.Fail("Invalid user identity."));

        try
        {
            var response = await vipService.ConfirmDemoPaymentAsync(userId, request, cancellationToken);
            return Ok(ApiResponse<ConfirmDemoPaymentResponse>.Ok(response, response.Message));
        }
        catch (Exception exception) when (exception is DbException or DbUpdateException or TimeoutException)
        {
            logger.LogError(exception, "Failed to confirm demo AI quota payment for user {UserId}.", userId);
            return StatusCode(StatusCodes.Status503ServiceUnavailable,
                ApiResponse<ConfirmDemoPaymentResponse>.Fail("Không thể cập nhật gói AI lúc này. Vui lòng thử lại sau."));
        }
    }
}

