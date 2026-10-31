namespace FashionAI.Core.Entities;

public class PostProduct
{
    public int PostId { get; set; }
    public int ProductId { get; set; }

    public Post Post { get; set; } = null!;
    public Product Product { get; set; } = null!;
}
