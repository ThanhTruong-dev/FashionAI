namespace FashionAI.Core.Entities;

public class PostTag
{
    public int Id { get; set; }
    public int PostId { get; set; }
    public int ProductId { get; set; }
    public double PositionX { get; set; }
    public double PositionY { get; set; }

    public Post Post { get; set; } = null!;
    public Product Product { get; set; } = null!;
}
