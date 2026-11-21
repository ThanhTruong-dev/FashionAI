using FashionAI.Core.DTOs.Vip;

namespace FashionAI.Core.Interfaces;

public interface IPaymentReconciliationService
{
    Task<PaymentOrderDto> ReconcileAsync(int userId, Guid orderId, long transactionId, CancellationToken ct);
}

public interface ISePayTransactionReader
{
    Task<SePayWebhookRequest> GetTransactionAsync(long transactionId, CancellationToken ct);
}
