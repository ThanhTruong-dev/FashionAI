namespace FashionAI.Core.Entities;

public class FashionProfileStyle
{
    public int FashionProfileId { get; set; }
    public int StyleId { get; set; }

    public FashionProfile FashionProfile { get; set; } = null!;
    public Style Style { get; set; } = null!;
}
