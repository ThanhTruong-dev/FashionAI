using FashionAI.API.Authorization;
using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Vip;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers.User;

[ApiController]
[Route("api/v1/vip")]
public sealed class VipController(IVipService vipService, IWebHostEnvironment environment, IConfiguration configuration) : ControllerBase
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

        var quota = await vipService.GetUserQuotaAsync(userId, cancellationToken);
        return Ok(ApiResponse<UserAiQuotaDto>.Ok(quota, "User AI quota loaded."));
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
        if (!environment.IsDevelopment() || !configuration.GetValue<bool>("Payments:EnableDemo"))
            return StatusCode(403, ApiResponse<ConfirmDemoPaymentResponse>.Fail("Thanh toán demo chỉ khả dụng trong môi trường Development."));
        if (request.PaymentId == Guid.Empty ||
            request.PackageId is not ("starter" or "inspiration" or "creator") ||
            request.PaymentMethod is not ("qr" or "momo" or "zalopay"))
            return BadRequest(ApiResponse<ConfirmDemoPaymentResponse>.Fail("Mã thanh toán, gói hoặc phương thức thanh toán không hợp lệ."));
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(ApiResponse<ConfirmDemoPaymentResponse>.Fail("Invalid user identity."));

        var response = await vipService.ConfirmDemoPaymentAsync(userId, request, cancellationToken);
        return Ok(ApiResponse<ConfirmDemoPaymentResponse>.Ok(response, response.Message));
    }
}

