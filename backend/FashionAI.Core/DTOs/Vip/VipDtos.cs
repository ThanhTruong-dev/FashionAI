namespace FashionAI.Core.DTOs.Vip;

public sealed class VipPlanDto
{
    public int Id { get; init; }
    public string Code { get; init; } = string.Empty;
    public string Name { get; init; } = string.Empty;
    public int Credits { get; init; }
    public int DurationDays { get; init; }
    public decimal Price { get; init; }
    public string PerCreditNote { get; init; } = string.Empty;
    public string Detail { get; init; } = string.Empty;
    public bool IsPopular { get; init; }
}

public sealed class AiCreditTransactionDto
{
    public int Id { get; init; }
    public int CreditChange { get; init; }
    public string Reason { get; init; } = string.Empty;
    public DateTime CreatedAt { get; init; }
}

public sealed class UserAiQuotaDto
{
    public int UserId { get; init; }
    public int QuotaBalance { get; init; }
    public bool IsVipActive { get; init; }
    public string? VipPlanName { get; init; }
    public DateTime? VipEndsAt { get; init; }
    public IReadOnlyList<AiCreditTransactionDto> RecentTransactions { get; init; } = [];
}

public sealed class ConfirmDemoPaymentRequest
{
    public Guid PaymentId { get; init; }
    public string PackageId { get; init; } = "inspiration"; // starter, inspiration, creator
    public string? PaymentMethod { get; init; } = "qr"; // qr, momo, zalopay
}

public sealed class ConfirmDemoPaymentResponse
{
    public bool Success { get; init; } = true;
    public string Message { get; init; } = string.Empty;
    public int AddedCredits { get; init; }
    public int NewQuotaBalance { get; init; }
    public int SubscriptionId { get; init; }
    public DateTime VipEndsAt { get; init; }
}

