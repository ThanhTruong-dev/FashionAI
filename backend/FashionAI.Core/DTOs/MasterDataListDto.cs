namespace FashionAI.Core.DTOs;

public sealed class MasterDataListDto
{
    public IReadOnlyList<MasterDataDto> Items { get; init; } = [];
    public int TotalCount { get; init; }
    public int PageNumber { get; init; }
    public int PageSize { get; init; }
    public int TotalPages { get; init; }
}
