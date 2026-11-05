namespace FashionAI.Core.Entities;

public class PostImage
{
    public int Id { get; set; }
    public int PostId { get; set; }
    public string ImageUrl { get; set; } = "";
    public int SortOrder { get; set; }

    public Post Post { get; set; } = null!;
}
