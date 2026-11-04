namespace FashionAI.Core.Entities;

public class PostProductTag
{
    public int Id { get; set; }
    public int PostId { get; set; }
    public int PostImageId { get; set; }
    public int ProductId { get; set; }
    public decimal PositionX { get; set; }
    public decimal PositionY { get; set; }
}
