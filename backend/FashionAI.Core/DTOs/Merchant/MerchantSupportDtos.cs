using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs.Merchant;

public sealed class CreateMerchantSupportRequest
{
    [Required, StringLength(200, MinimumLength = 3)] public string Subject { get; init; } = "";
    [Required, RegularExpression("^(products|campaigns|payments|account|other)$")] public string Category { get; init; } = "other";
    [Required, StringLength(10000, MinimumLength = 3)] public string Content { get; init; } = "";
}
public sealed class ReplyMerchantSupportRequest
{
    [Required, StringLength(10000, MinimumLength = 1)] public string Content { get; init; } = "";
}
public sealed class ReadMerchantSupportRequest
{
    [Range(1, int.MaxValue)] public int LastReadMessageId { get; init; }
}
public sealed class MerchantSupportStatusRequest
{
    [Required, RegularExpression("^(open|in_progress|resolved|closed)$")] public string Status { get; init; } = "";
}
public sealed record MerchantSupportRow(int Id, string Subject, string Category, string Status, string ShopName, DateTime UpdatedAt, int UnreadCount);
public sealed record MerchantSupportPage(IReadOnlyList<MerchantSupportRow> Items, int TotalCount, int Page, int TotalPages);
public sealed record MerchantSupportMessageDto(int Id, string Content, string SenderName, string SenderRole, bool IsMine, DateTime CreatedAt);
public sealed record MerchantSupportDetail(int Id, string Subject, string Category, string Status, string ShopName, IReadOnlyList<MerchantSupportMessageDto> Messages, bool HasOlderMessages);
public sealed record MerchantSupportNotifications(int UnreadCount, IReadOnlyList<MerchantSupportRow> Items);
public sealed class MerchantSupportException(int statusCode, string message) : Exception(message)
{
    public int StatusCode { get; } = statusCode;
}
