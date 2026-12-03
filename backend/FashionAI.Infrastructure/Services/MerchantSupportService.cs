using System.Data;
using FashionAI.Core.DTOs.Merchant;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Services;

public sealed class MerchantSupportService(AppDbContext db) : IMerchantSupportService
{
    private async Task<int> ActorAsync(Guid publicId, bool admin, CancellationToken ct)
    {
        var id = await db.Users.Where(x => x.PublicId == publicId && x.Status == "active").Select(x => (int?)x.Id).SingleOrDefaultAsync(ct);
        if (id is null) throw new MerchantSupportException(403, "Tài khoản không được phép sử dụng chức năng này.");
        var canAccess = admin
            ? await db.UserRoles.AnyAsync(x => x.UserId == id.Value && x.Role.Code == "Admin", ct)
            : await db.Merchants.AnyAsync(x => x.OwnerUserId == id.Value, ct);
        if (!canAccess)
            throw new MerchantSupportException(403, "Bạn không có quyền xem phản hồi nhà bán hàng.");
        return id.Value;
    }

    private IQueryable<MerchantSupportTicket> Visible(int userId, bool admin) =>
        db.MerchantSupportTickets.Where(x => admin || x.Merchant.OwnerUserId == userId);

    private IQueryable<MerchantSupportMessage> Unread(int userId, bool admin) =>
        from message in db.MerchantSupportMessages
        join read in db.MerchantSupportReads.Where(x => x.UserId == userId) on message.TicketId equals read.TicketId into reads
        from read in reads.DefaultIfEmpty()
        where (admin || message.Ticket.Merchant.OwnerUserId == userId)
            && (admin ? message.SenderRole == "Merchant" : message.SenderRole == "Admin")
            && message.SenderUserId != userId && message.Id > (read == null ? 0 : read.LastReadMessageId)
        select message;

    private async Task<List<MerchantSupportRow>> RowsAsync(IQueryable<MerchantSupportTicket> query, int actor, bool admin, CancellationToken ct)
    {
        var rows = await query.Select(x => new MerchantSupportRow(x.Id, x.Subject, x.Category, x.Status, x.Merchant.ShopName, x.UpdatedAt, 0)).ToListAsync(ct);
        var ids = rows.Select(x => x.Id).ToArray();
        var counts = await Unread(actor, admin).Where(x => ids.Contains(x.TicketId)).GroupBy(x => x.TicketId)
            .Select(x => new { Id = x.Key, Count = x.Count() }).ToDictionaryAsync(x => x.Id, x => x.Count, ct);
        return rows.Select(x => x with { UnreadCount = counts.GetValueOrDefault(x.Id) }).ToList();
    }

    public async Task<MerchantSupportPage> ListAsync(Guid userId, bool isAdmin, int page, CancellationToken ct)
    {
        var actor = await ActorAsync(userId, isAdmin, ct);
        var query = Visible(actor, isAdmin).AsNoTracking();
        var count = await query.CountAsync(ct);
        page = Math.Clamp(page, 1, Math.Max(1, (int)Math.Ceiling(count / 20d)));
        var rows = await RowsAsync(query.OrderByDescending(x => x.UpdatedAt).ThenByDescending(x => x.Id).Skip((page - 1) * 20).Take(20), actor, isAdmin, ct);
        return new(rows, count, page, Math.Max(1, (int)Math.Ceiling(count / 20d)));
    }

    public async Task<MerchantSupportDetail> GetAsync(Guid userId, bool isAdmin, int ticketId, int? beforeMessageId, CancellationToken ct)
    {
        var actor = await ActorAsync(userId, isAdmin, ct);
        var ticket = await Visible(actor, isAdmin).AsNoTracking().Where(x => x.Id == ticketId)
            .Select(x => new { x.Id, x.Subject, x.Category, x.Status, x.Merchant.ShopName }).SingleOrDefaultAsync(ct)
            ?? throw new MerchantSupportException(404, "Không tìm thấy phản hồi.");
        var messages = await db.MerchantSupportMessages.AsNoTracking().Where(x => x.TicketId == ticketId && (!beforeMessageId.HasValue || x.Id < beforeMessageId.Value))
            .OrderByDescending(x => x.Id).Take(101)
            .Select(x => new MerchantSupportMessageDto(x.Id, x.Content,
                db.UserProfiles.Where(profile => profile.UserId == x.SenderUserId).Select(profile => profile.DisplayName).FirstOrDefault() ?? "Thành viên",
                x.SenderRole, x.SenderUserId == actor, x.CreatedAt)).ToListAsync(ct);
        return new(ticket.Id, ticket.Subject, ticket.Category, ticket.Status, ticket.ShopName, messages.Take(100).Reverse().ToList(), messages.Count > 100);
    }

    public async Task<int> CreateAsync(Guid userId, CreateMerchantSupportRequest request, CancellationToken ct)
    {
        if (request.Subject.Trim().Length < 3 || request.Content.Trim().Length < 3)
            throw new MerchantSupportException(400, "Vui lòng nhập tiêu đề và nội dung phản hồi.");
        var actor = await ActorAsync(userId, false, ct);
        var merchantId = await db.Merchants.Where(x => x.OwnerUserId == actor).OrderBy(x => x.Id).Select(x => (int?)x.Id).FirstOrDefaultAsync(ct)
            ?? throw new MerchantSupportException(403, "Tài khoản chưa có hồ sơ nhà bán hàng.");
        await using var transaction = await db.Database.BeginTransactionAsync(ct);
        var ticket = new MerchantSupportTicket { MerchantId = merchantId, Subject = request.Subject.Trim(), Category = request.Category };
        db.MerchantSupportTickets.Add(ticket);
        await db.SaveChangesAsync(ct);
        db.MerchantSupportMessages.Add(new MerchantSupportMessage { TicketId = ticket.Id, SenderUserId = actor, Content = request.Content.Trim() });
        await db.SaveChangesAsync(ct);
        await transaction.CommitAsync(ct);
        return ticket.Id;
    }

    public async Task ReplyAsync(Guid userId, bool isAdmin, int ticketId, ReplyMerchantSupportRequest request, CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(request.Content)) throw new MerchantSupportException(400, "Nội dung trả lời không được để trống.");
        var actor = await ActorAsync(userId, isAdmin, ct);
        await using var transaction = await db.Database.BeginTransactionAsync(IsolationLevel.Serializable, ct);
        var ticket = await Visible(actor, isAdmin).SingleOrDefaultAsync(x => x.Id == ticketId, ct)
            ?? throw new MerchantSupportException(404, "Không tìm thấy phản hồi.");
        if (ticket.Status == "closed") throw new MerchantSupportException(409, "Trao đổi đã đóng. Admin cần mở lại để tiếp tục trả lời.");
        db.MerchantSupportMessages.Add(new MerchantSupportMessage { TicketId = ticket.Id, SenderUserId = actor, SenderRole = isAdmin ? "Admin" : "Merchant", Content = request.Content.Trim() });
        if (isAdmin)
        {
            if (ticket.Status == "open") ticket.Status = "in_progress";
        }
        else if (ticket.Status is "resolved" or "answered")
        {
            ticket.Status = "open";
        }
        ticket.UpdatedAt = DateTime.UtcNow;
        await db.SaveChangesAsync(ct);
        await transaction.CommitAsync(ct);
    }

    public async Task MarkReadAsync(Guid userId, bool isAdmin, int ticketId, int lastReadMessageId, CancellationToken ct)
    {
        var actor = await ActorAsync(userId, isAdmin, ct);
        if (!await Visible(actor, isAdmin).AnyAsync(x => x.Id == ticketId, ct) ||
            !await db.MerchantSupportMessages.AnyAsync(x => x.TicketId == ticketId && x.Id == lastReadMessageId, ct))
            throw new MerchantSupportException(404, "Không tìm thấy phản hồi hoặc tin nhắn.");
        await using var transaction = await db.Database.BeginTransactionAsync(IsolationLevel.Serializable, ct);
        var read = await db.MerchantSupportReads.SingleOrDefaultAsync(x => x.TicketId == ticketId && x.UserId == actor, ct);
        if (read is null) db.MerchantSupportReads.Add(new MerchantSupportRead { TicketId = ticketId, UserId = actor, LastReadMessageId = lastReadMessageId });
        else read.LastReadMessageId = Math.Max(read.LastReadMessageId, lastReadMessageId);
        await db.SaveChangesAsync(ct);
        await transaction.CommitAsync(ct);
    }

    public async Task SetStatusAsync(Guid userId, int ticketId, string status, CancellationToken ct)
    {
        if (status is not ("open" or "in_progress" or "resolved" or "closed"))
            throw new MerchantSupportException(400, "Trạng thái không hợp lệ.");
        var actor = await ActorAsync(userId, true, ct);
        await using var transaction = await db.Database.BeginTransactionAsync(IsolationLevel.Serializable, ct);
        var ticket = await Visible(actor, true).SingleOrDefaultAsync(x => x.Id == ticketId, ct)
            ?? throw new MerchantSupportException(404, "Không tìm thấy phản hồi.");
        if (string.Equals(ticket.Status, status, StringComparison.OrdinalIgnoreCase))
        {
            await transaction.CommitAsync(ct);
            return;
        }

        var now = DateTime.UtcNow;
        ticket.Status = status;
        ticket.UpdatedAt = now;

        // Notify Merchant via unread support message whenever Admin moves ticket to in_progress or resolved/closed
        if (status is "in_progress" or "resolved" or "closed")
        {
            var statusLabel = status switch
            {
                "in_progress" => "Đang xử lý",
                "resolved" => "Đã xử lý",
                "closed" => "Đã xử lý (Đóng trao đổi)",
                _ => status
            };
            db.MerchantSupportMessages.Add(new MerchantSupportMessage
            {
                TicketId = ticket.Id,
                SenderUserId = actor,
                SenderRole = "Admin",
                Content = $"[Cập nhật trạng thái] Quản trị viên đã chuyển phản hồi của bạn sang trạng thái: {statusLabel}.",
                CreatedAt = now
            });
        }

        await db.SaveChangesAsync(ct);
        await transaction.CommitAsync(ct);
    }

    public async Task<MerchantSupportNotifications> NotificationsAsync(Guid userId, bool isAdmin, CancellationToken ct)
    {
        var actor = await ActorAsync(userId, isAdmin, ct);
        var unread = Unread(actor, isAdmin);
        var count = await unread.CountAsync(ct);
        var ids = await unread.GroupBy(x => x.TicketId).OrderByDescending(x => x.Max(message => message.Id)).Take(5).Select(x => x.Key).ToArrayAsync(ct);
        var rows = await RowsAsync(Visible(actor, isAdmin).AsNoTracking().Where(x => ids.Contains(x.Id)).OrderByDescending(x => x.UpdatedAt), actor, isAdmin, ct);
        return new(count, rows);
    }
}
