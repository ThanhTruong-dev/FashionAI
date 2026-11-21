namespace FashionAI.Core.Entities;

public sealed class PaymentOrder
{
    public Guid Id { get; set; }
    public string Code { get; set; } = "";
    public int UserId { get; set; }
    public int PlanId { get; set; }
    public string PackageCode { get; set; } = "";
    public string PlanName { get; set; } = "";
    public decimal Amount { get; set; }
    public int Credits { get; set; }
    public int DurationDays { get; set; }
    public string Status { get; set; } = "Pending";
    public string Mode { get; set; } = "test";
    public string BankCode { get; set; } = "";
    public string AccountNumber { get; set; } = "";
    public string AccountName { get; set; } = "";
    public DateTime CreatedAt { get; set; }
    public DateTime ExpiresAt { get; set; }
    public DateTime? PaidAt { get; set; }
    public int? CreditTransactionId { get; set; }
    public User User { get; set; } = null!;
    public VipPlan Plan { get; set; } = null!;
    public AiCreditTransaction? CreditTransaction { get; set; }
}

public sealed class SePayTransaction
{
    public long Id { get; set; }
    public string Mode { get; set; } = "test";
    public Guid? OrderId { get; set; }
    public decimal Amount { get; set; }
    public string Outcome { get; set; } = "";
    public DateTime ReceivedAt { get; set; }
    public PaymentOrder? Order { get; set; }
}
