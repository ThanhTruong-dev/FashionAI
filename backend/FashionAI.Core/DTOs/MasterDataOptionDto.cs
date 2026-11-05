namespace FashionAI.Core.DTOs;

public sealed class MasterDataOptionDto
{
    public string GroupType { get; init; } = string.Empty;
    public string DisplayName { get; init; } = string.Empty;
    public string Code { get; init; } = string.Empty;
    public int DisplayOrder { get; init; }
}
