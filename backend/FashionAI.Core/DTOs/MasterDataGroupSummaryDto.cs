namespace FashionAI.Core.DTOs;

public sealed class MasterDataGroupSummaryDto
{
    public string GroupType { get; init; } = string.Empty;
    public int TotalCount { get; init; }
    public int ActiveCount { get; init; }
    public int InactiveCount { get; init; }
}
