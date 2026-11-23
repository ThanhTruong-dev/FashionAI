using FashionAI.Core.DTOs.Vip;

namespace FashionAI.Core.Interfaces;

public interface IPaymentReconciliationService
{
    Task<PaymentOrderDto> ReconcileAsync(int userId, Guid orderId, long transactionId, CancellationToken ct);
    Task<PaymentOrderDto> TryAutoSyncPendingOrderAsync(int userId, Guid orderId, CancellationToken ct);
}

public interface ISePayTransactionReader
{
    Task<SePayWebhookRequest> GetTransactionAsync(long transactionId, CancellationToken ct);
    Task<IReadOnlyList<SePayWebhookRequest>> ListRecentIncomingAsync(string accountNumber, int limit, CancellationToken ct) =>
        Task.FromResult<IReadOnlyList<SePayWebhookRequest>>([]);
}
