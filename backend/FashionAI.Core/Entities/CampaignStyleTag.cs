namespace FashionAI.Core.Entities;

public class CampaignStyleTag
{
    public int CampaignId { get; set; }
    public int StyleId { get; set; }

    public Campaign Campaign { get; set; } = null!;
    public Style Style { get; set; } = null!;
}
