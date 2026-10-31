namespace FashionAI.Core.Entities;

public class VipSubscription
{
    public int Id { get; set; }
    public int UserId { get; set; }
    public int PlanId { get; set; }
    public DateTime StartsAt { get; set; }
    public DateTime EndsAt { get; set; }
    public string Status { get; set; } = "active";

    public User User { get; set; } = null!;
    public VipPlan Plan { get; set; } = null!;
}
