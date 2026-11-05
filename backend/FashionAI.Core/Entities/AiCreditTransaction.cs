namespace FashionAI.Core.Entities;

public class AiCreditTransaction
{
    public int Id { get; set; }
    public int UserId { get; set; }
    public int? SubscriptionId { get; set; }
    public int? RequestId { get; set; }
    public int CreditChange { get; set; }
    public string Reason { get; set; } = "";

    public User User { get; set; } = null!;
    public VipSubscription? Subscription { get; set; }
    public AiAnalysisRequest? Request { get; set; }
}
