using FashionAI.Core.DTOs;

namespace FashionAI.Core.Interfaces;

public interface IFashionProfileService
{
    Task<FashionProfileResult<FashionProfileDto>> GetAsync(Guid userId, CancellationToken cancellationToken);
    Task<FashionProfileResult<FashionProfileDto>> UpdateAsync(Guid userId, UpdateFashionProfileDto request, CancellationToken cancellationToken);
    Task<FashionProfileResult<FashionProfileSummaryDto>> GetSummaryAsync(Guid userId, CancellationToken cancellationToken);
}

public sealed record FashionProfileResult<T>(int StatusCode, T? Data, string Message, IReadOnlyDictionary<string, string[]>? Errors = null);
