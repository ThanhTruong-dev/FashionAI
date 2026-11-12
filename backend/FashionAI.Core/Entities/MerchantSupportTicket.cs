namespace FashionAI.Core.Entities;

public sealed class MerchantSupportTicket
{
    public int Id { get; set; }
    public int MerchantId { get; set; }
    public string Subject { get; set; } = "";
    public string Category { get; set; } = "other";
    public string Status { get; set; } = "open";
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
    public Merchant Merchant { get; set; } = null!;
}

public sealed class MerchantSupportMessage
{
    public int Id { get; set; }
    public int TicketId { get; set; }
    public int SenderUserId { get; set; }
    public string SenderRole { get; set; } = "Merchant";
    public string Content { get; set; } = "";
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public MerchantSupportTicket Ticket { get; set; } = null!;
    public User SenderUser { get; set; } = null!;
}

public sealed class MerchantSupportRead
{
    public int TicketId { get; set; }
    public int UserId { get; set; }
    public int LastReadMessageId { get; set; }
    public MerchantSupportTicket Ticket { get; set; } = null!;
    public User User { get; set; } = null!;
}
