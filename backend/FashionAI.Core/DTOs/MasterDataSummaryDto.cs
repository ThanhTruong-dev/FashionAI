namespace FashionAI.Core.DTOs;

public sealed class MasterDataSummaryDto
{
    public MasterDataGroupSummaryDto StyleTags { get; init; } = new();
    public MasterDataGroupSummaryDto Occasions { get; init; } = new();
    public MasterDataGroupSummaryDto ProductCategories { get; init; } = new();
}
