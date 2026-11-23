using System.Collections.Concurrent;
using FashionAI.Core.DTOs.Vip;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace FashionAI.Infrastructure.Services;

public sealed class PaymentReconciliationService(AppDbContext db, IPaymentService payments,
    ISePayTransactionReader sepay, IOptions<SePayOptions> options, ILogger<PaymentReconciliationService>? logger = null) : IPaymentReconciliationService
{
    private static readonly ConcurrentDictionary<Guid, DateTime> LastPolledUtc = new();
    private static readonly TimeSpan MinPollInterval = TimeSpan.FromSeconds(4);

    public async Task<PaymentOrderDto> ReconcileAsync(int userId, Guid orderId, long transactionId, CancellationToken ct)
    {
        var order = await db.PaymentOrders.AsNoTracking().SingleOrDefaultAsync(x => x.Id == orderId && x.UserId == userId, ct)
            ?? throw new PaymentException(404, "Không tìm thấy đơn thanh toán.");
        if (options.Value.Mode != "live" || order.Mode != "live")
            throw new PaymentException(409, "Đơn này chưa thuộc chế độ thanh toán Live.");
        var verified = await sepay.GetTransactionAsync(transactionId, ct);
        if (SePayPaymentService.ExtractOrderCode(verified.Code, verified.Content) != order.Code)
            throw new PaymentException(409, "Giao dịch không khớp mã đơn thanh toán.");
        var outcome = SePayPaymentService.GetOutcome(verified, order);
        if (outcome is not ("Paid" or "AlreadyPaid"))
            throw new PaymentException(409, "Giao dịch không khớp tài khoản, số tiền hoặc thời hạn đơn. Cần đối soát thủ công.");
        // Uses exactly the same transaction lock and deduplication as genuine webhooks.
        await payments.HandleWebhookAsync(verified, ct);
        var result = await payments.GetAsync(userId, orderId, ct);
        if (result.Status != "Paid")
            throw new PaymentException(409, "Giao dịch đã được ghi nhận nhưng chưa thể xác nhận đơn. Cần kiểm tra lịch sử đối soát.");
        return result;
    }

    public async Task<PaymentOrderDto> TryAutoSyncPendingOrderAsync(int userId, Guid orderId, CancellationToken ct)
    {
        var order = await db.PaymentOrders.AsNoTracking().SingleOrDefaultAsync(x => x.Id == orderId && x.UserId == userId, ct);
        if (order is null)
            return await payments.GetAsync(userId, orderId, ct);

        var now = DateTime.UtcNow;
        if (order.Status == "Pending" &&
            order.ExpiresAt > now &&
            options.Value.Mode == "live" &&
            order.Mode == "live" &&
            !string.IsNullOrWhiteSpace(options.Value.ApiToken))
        {
            var shouldPoll = true;
            if (LastPolledUtc.TryGetValue(orderId, out var lastPolled) && now - lastPolled < MinPollInterval)
                shouldPoll = false;

            if (shouldPoll)
            {
                LastPolledUtc[orderId] = now;
                if (LastPolledUtc.Count > 500)
                {
                    var cutoff = now.AddMinutes(-35);
                    foreach (var pair in LastPolledUtc)
                        if (pair.Value < cutoff) LastPolledUtc.TryRemove(pair.Key, out _);
                }

                try
                {
                    var recent = await sepay.ListRecentIncomingAsync(order.AccountNumber, 20, ct);
                    foreach (var tx in recent)
                    {
                        if (SePayPaymentService.ExtractOrderCode(tx.Code, tx.Content) != order.Code)
                            continue;
                        var outcome = SePayPaymentService.GetOutcome(tx, order);
                        if (outcome is "Paid" or "AlreadyPaid")
                        {
                            await payments.HandleWebhookAsync(tx, ct);
                            LastPolledUtc.TryRemove(orderId, out _);
                            break;
                        }
                    }
                }
                catch (Exception ex) when (ex is not OperationCanceledException)
                {
                    logger?.LogWarning(ex, "SePay auto-sync poll failed for order {OrderId}; keeping Pending state.", orderId);
                }
            }
        }

        return await payments.GetAsync(userId, orderId, ct);
    }
}
