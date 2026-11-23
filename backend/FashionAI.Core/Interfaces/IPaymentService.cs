using FashionAI.Core.DTOs.Vip;

namespace FashionAI.Core.Interfaces;

public interface IPaymentService
{
    bool AuthenticateWebhook(string authorization);
    Task<PaymentOrderDto> CreateAsync(int userId, CreatePaymentRequest request, CancellationToken ct);
    Task<PaymentOrderDto> CreateCampaignPaymentAsync(int userId, int campaignId, Guid requestId, CancellationToken ct);
    Task<PaymentOrderDto> GetAsync(int userId, Guid id, CancellationToken ct);
    Task HandleWebhookAsync(SePayWebhookRequest request, CancellationToken ct);
}
