using FashionAI.Core.DTOs;

namespace FashionAI.Core.Interfaces;

public interface IAccountManagementService
{
    Task<AccountOperationResult<UserProfileDto>> GetProfileAsync(Guid userId, CancellationToken cancellationToken);
    Task<AccountOperationResult<UserProfileDto>> UpdateProfileAsync(Guid userId, UpdateProfileDto request, CancellationToken cancellationToken);
    Task<AccountOperationResult<UserProfileDto>> UpdateEmailAsync(Guid userId, UpdateEmailDto request, CancellationToken cancellationToken);
    Task<AccountOperationResult<UserProfileDto>> UpdatePrivacyAsync(Guid userId, UpdatePrivacySettingsDto request, CancellationToken cancellationToken);
    Task<AccountOperationResult<bool>> ChangePasswordAsync(Guid userId, ChangePasswordDto request, CancellationToken cancellationToken);
    Task<AccountOperationResult<AccountSecurityDto>> GetSecurityAsync(Guid userId, Guid sessionId, CancellationToken cancellationToken);
    Task<AccountOperationResult<IReadOnlyList<LoginSessionDto>>> GetSessionsAsync(Guid userId, Guid sessionId, CancellationToken cancellationToken);
    Task<AccountOperationResult<int>> LogoutOtherSessionsAsync(Guid userId, Guid sessionId, CancellationToken cancellationToken);
    Task<AccountOperationResult<DataExportResponseDto>> RequestDataExportAsync(Guid userId, RequestDataExportDto request, CancellationToken cancellationToken);
    Task<AccountOperationResult<DeleteAccountResponseDto>> RequestDeletionAsync(Guid userId, DeleteAccountDto request, CancellationToken cancellationToken);
}

public sealed record AccountOperationResult<T>(int StatusCode, T? Data, string Message, IReadOnlyDictionary<string, string[]>? Errors = null);
