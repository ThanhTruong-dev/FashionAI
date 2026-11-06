using FashionAI.Core.DTOs;

namespace FashionAI.Core.Interfaces;

public interface IMasterDataRepository
{
    Task<IReadOnlyList<MasterDataDto>> GetAllAsync(CancellationToken cancellationToken);
    Task<MasterDataDto?> FindAsync(string groupType, int id, CancellationToken cancellationToken);
    Task<MasterDataDto?> FindByCodeAsync(string groupType, string code, CancellationToken cancellationToken);
    Task<bool> CodeExistsAsync(string groupType, string code, int? exceptId, CancellationToken cancellationToken);
    Task<bool> IsOccasionCodeInUseAsync(string code, CancellationToken cancellationToken);
    Task<IReadOnlyList<MasterDataOptionDto>> GetActiveOptionsAsync(string groupType, CancellationToken cancellationToken);
    Task<MasterDataWriteResult> CreateAsync(CreateMasterDataDto request, string code, DateTime now, CancellationToken cancellationToken);
    Task<MasterDataWriteResult> UpdateAsync(string groupType, int id, UpdateMasterDataDto request, string code, DateTime now, CancellationToken cancellationToken);
    Task<MasterDataWriteResult> SetStatusAsync(string groupType, int id, bool isActive, DateTime now, CancellationToken cancellationToken);
}

public enum MasterDataWriteResult
{
    Success,
    NotFound,
    Duplicate
}
