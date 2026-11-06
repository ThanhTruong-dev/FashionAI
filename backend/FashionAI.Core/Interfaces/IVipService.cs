using FashionAI.Core.DTOs.Vip;

namespace FashionAI.Core.Interfaces;

public interface IVipService
{
    Task<IReadOnlyList<VipPlanDto>> GetPlansAsync(CancellationToken cancellationToken);
    Task<UserAiQuotaDto> GetUserQuotaAsync(int userId, CancellationToken cancellationToken);
    Task<ConfirmDemoPaymentResponse> ConfirmDemoPaymentAsync(int userId, ConfirmDemoPaymentRequest request, CancellationToken cancellationToken);
    Task EnsureWelcomeQuotaAsync(int userId, CancellationToken cancellationToken);
    Task<bool> HasAvailableQuotaAsync(int userId, CancellationToken cancellationToken);
    Task DeductAiQuotaAsync(int userId, int? requestId, CancellationToken cancellationToken);
}

