using FashionAI.Core.DTOs.Vip;

namespace FashionAI.Core.Interfaces;

public interface IVipService
{
    Task<IReadOnlyList<VipPlanDto>> GetPlansAsync(CancellationToken cancellationToken);
    Task<UserAiQuotaDto> GetUserQuotaAsync(int userId, CancellationToken cancellationToken);
    Task<ConfirmDemoPaymentResponse> ConfirmDemoPaymentAsync(int userId, ConfirmDemoPaymentRequest request, CancellationToken cancellationToken);
    Task EnsureWelcomeQuotaAsync(int userId, CancellationToken cancellationToken);
    Task<int?> TryReserveAiQuotaAsync(int userId, CancellationToken cancellationToken);
    Task FinalizeAiQuotaAsync(int userId, int reservationId, int? requestId, CancellationToken cancellationToken);
    Task RefundAiQuotaAsync(int userId, int reservationId, CancellationToken cancellationToken);
}

