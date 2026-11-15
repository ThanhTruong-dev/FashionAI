using FashionAI.Core.DTOs.Merchant;

namespace FashionAI.Core.Interfaces;

public interface IMerchantSupportService
{
    Task<MerchantSupportPage> ListAsync(Guid userId, bool isAdmin, int page, CancellationToken ct);
    Task<MerchantSupportDetail> GetAsync(Guid userId, bool isAdmin, int ticketId, int? beforeMessageId, CancellationToken ct);
    Task<int> CreateAsync(Guid userId, CreateMerchantSupportRequest request, CancellationToken ct);
    Task ReplyAsync(Guid userId, bool isAdmin, int ticketId, ReplyMerchantSupportRequest request, CancellationToken ct);
    Task MarkReadAsync(Guid userId, bool isAdmin, int ticketId, int lastReadMessageId, CancellationToken ct);
    Task SetStatusAsync(Guid userId, int ticketId, string status, CancellationToken ct);
    Task<MerchantSupportNotifications> NotificationsAsync(Guid userId, bool isAdmin, CancellationToken ct);
}
