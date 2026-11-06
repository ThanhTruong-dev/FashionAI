using FashionAI.Core.DTOs;

namespace FashionAI.Core.Interfaces;

public interface IMasterDataService
{
    Task<MasterDataOperationResult<MasterDataListDto>> GetListAsync(MasterDataQueryDto query, CancellationToken cancellationToken);
    Task<MasterDataOperationResult<MasterDataSummaryDto>> GetSummaryAsync(CancellationToken cancellationToken);
    Task<MasterDataOperationResult<MasterDataDto>> GetByIdAsync(string groupType, int id, CancellationToken cancellationToken);
    Task<MasterDataOperationResult<MasterDataDto>> CreateAsync(CreateMasterDataDto request, CancellationToken cancellationToken);
    Task<MasterDataOperationResult<MasterDataDto>> UpdateAsync(string groupType, int id, UpdateMasterDataDto request, CancellationToken cancellationToken);
    Task<MasterDataOperationResult<MasterDataDto>> UpdateStatusAsync(string groupType, int id, UpdateMasterDataStatusDto request, CancellationToken cancellationToken);
    Task<MasterDataOperationResult<IReadOnlyList<MasterDataOptionDto>>> GetActiveOptionsAsync(string groupType, CancellationToken cancellationToken);
}

public sealed record MasterDataOperationResult<T>(int StatusCode, T? Data, string Message, IReadOnlyDictionary<string, string[]>? Errors = null);
