using FashionAI.Core.DTOs.Vip;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;

namespace FashionAI.Infrastructure.Services;

public sealed class PaymentReconciliationService(AppDbContext db, IPaymentService payments,
    ISePayTransactionReader sepay, IOptions<SePayOptions> options) : IPaymentReconciliationService
{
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
}
