using FashionAI.API.Authorization;
using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Vip;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.RateLimiting;

namespace FashionAI.API.Controllers.User;

[ApiController]
[Authorize]
[Route("api/v1/payments")]
public sealed class PaymentsController(IPaymentService payments, IPaymentReconciliationService reconciliation) : ControllerBase
{
    [HttpPost]
    public async Task<IActionResult> Create(CreatePaymentRequest request, CancellationToken ct)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(ApiResponse<PaymentOrderDto>.Fail("Invalid user identity."));
        var order = await payments.CreateAsync(userId, request, ct);
        return StatusCode(201, ApiResponse<PaymentOrderDto>.Ok(order, "Đã tạo đơn thanh toán."));
    }

    [HttpGet("{id:guid}")]
    public async Task<IActionResult> Get(Guid id, CancellationToken ct)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(ApiResponse<PaymentOrderDto>.Fail("Invalid user identity."));
        return Ok(ApiResponse<PaymentOrderDto>.Ok(await reconciliation.TryAutoSyncPendingOrderAsync(userId, id, ct), "Đã tải trạng thái thanh toán."));
    }

    [HttpPost("{id:guid}/reconcile")]
    [EnableRateLimiting("payment-reconciliation")]
    public async Task<IActionResult> Reconcile(Guid id, ReconcilePaymentRequest request, CancellationToken ct)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(ApiResponse<PaymentOrderDto>.Fail("Invalid user identity."));
        var order = await reconciliation.ReconcileAsync(userId, id, request.TransactionId, ct);
        return Ok(ApiResponse<PaymentOrderDto>.Ok(order, "Đã đối soát thanh toán với SePay."));
    }
}

[ApiController]
[AllowAnonymous]
[Route("api/v1/webhooks/sepay")]
public sealed class SePayWebhookController(IPaymentService payments) : ControllerBase
{
    [HttpPost]
    [RequestSizeLimit(32768)]
    public async Task<IActionResult> Receive(SePayWebhookRequest request, CancellationToken ct)
    {
        if (!payments.AuthenticateWebhook(Request.Headers.Authorization.ToString()))
            return Unauthorized(ApiResponse<object>.Fail("Invalid webhook credentials."));
        await payments.HandleWebhookAsync(request, ct);
        return StatusCode(201, ApiResponse<object>.Ok(null!, "Webhook received."));
    }
}
