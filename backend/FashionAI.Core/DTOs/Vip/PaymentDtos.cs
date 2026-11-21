using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs.Vip;

public sealed class CreatePaymentRequest
{
    public Guid RequestId { get; init; }
    [Required, RegularExpression("^(starter|inspiration|creator)$")]
    public string PackageCode { get; init; } = "";
}

public sealed class PaymentOrderDto
{
    public Guid Id { get; init; }
    public string Code { get; init; } = "";
    public string PlanName { get; init; } = "";
    public decimal Amount { get; init; }
    public int Credits { get; init; }
    public string Status { get; init; } = "";
    public string Mode { get; init; } = "";
    public string BankCode { get; init; } = "";
    public string AccountNumber { get; init; } = "";
    public string AccountName { get; init; } = "";
    public string QrUrl { get; init; } = "";
    public DateTime ExpiresAt { get; init; }
    public DateTime? PaidAt { get; init; }
}

public sealed class SePayWebhookRequest
{
    [Range(0, long.MaxValue)]
    public long Id { get; init; }
    [Required, MaxLength(100)]
    public string AccountNumber { get; init; } = "";
    [MaxLength(100)]
    public string? SubAccount { get; init; }
    [Required, MaxLength(10)]
    public string TransferType { get; init; } = "";
    public decimal TransferAmount { get; init; }
    [MaxLength(40)]
    public string? TransactionDate { get; init; }
    [MaxLength(100)]
    public string? Code { get; init; }
    [MaxLength(10000)]
    public string? Content { get; init; }
}

public sealed class PaymentException(int statusCode, string message) : Exception(message)
{
    public int StatusCode { get; } = statusCode;
}

public sealed class ReconcilePaymentRequest
{
    [Range(1, long.MaxValue)]
    public long TransactionId { get; init; }
}
