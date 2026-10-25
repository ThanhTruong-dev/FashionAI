namespace FashionAI.Core.Entities;

public class Post
{
    public int Id { get; set; }
    public int AuthorId { get; set; }
    public string ImageUrl { get; set; } = string.Empty;
    public string Caption { get; set; } = string.Empty;
    public bool IsSponsored { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public User Author { get; set; } = null!;
    public ICollection<PostTag> Tags { get; set; } = new List<PostTag>();
}
