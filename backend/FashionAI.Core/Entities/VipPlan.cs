namespace FashionAI.Core.Entities;

public class VipPlan
{
    public int Id { get; set; }
    public string Name { get; set; } = "";
    public int CreditsPerPeriod { get; set; }
    public int DurationDays { get; set; }
    public decimal DemoPrice { get; set; }

}
