using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs.Posts;

public sealed class CreatePostRequest
{
    [Required, StringLength(2000, MinimumLength = 1)]
    public string Caption { get; init; } = string.Empty;

    [Required, MinLength(1), MaxLength(6)]
    public List<string> ImageUrls { get; init; } = [];

    public List<ProductTagRequest> Tags { get; init; } = [];
}

public sealed class ProductTagRequest
{
    [Range(1, int.MaxValue)]
    public int ProductId { get; init; }

    public int? ImageId { get; init; }
    public int? ImageIndex { get; init; }

    [Range(typeof(decimal), "0", "1")]
    public decimal PositionX { get; init; }

    [Range(typeof(decimal), "0", "1")]
    public decimal PositionY { get; init; }
}

public sealed class AddProductTagRequest
{
    [Range(1, int.MaxValue)]
    public int ProductId { get; init; }
    public int? ImageId { get; init; }
    public int? ImageIndex { get; init; }
    [Range(typeof(decimal), "0", "1")]
    public decimal PositionX { get; init; }
    [Range(typeof(decimal), "0", "1")]
    public decimal PositionY { get; init; }
}

public sealed class UpdatePostRequest
{
    [Required, StringLength(2000, MinimumLength = 1)]
    public string Caption { get; init; } = string.Empty;

    [MaxLength(6)]
    public List<string>? ImageUrls { get; init; }
}
