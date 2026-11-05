namespace FashionAI.Core.DTOs;

public sealed class MasterDataDto
{
    public int Id { get; init; }
    public string GroupType { get; init; } = string.Empty;
    public string DisplayName { get; init; } = string.Empty;
    public string Code { get; init; } = string.Empty;
    public string? Description { get; init; }
    public int DisplayOrder { get; init; }
    public bool IsActive { get; init; }
    public DateTime CreatedAt { get; init; }
    public DateTime UpdatedAt { get; init; }
}
