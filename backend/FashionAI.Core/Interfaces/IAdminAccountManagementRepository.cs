using FashionAI.Core.DTOs.Admin;

namespace FashionAI.Core.Interfaces;

public interface IAdminAccountManagementRepository
{
    Task<AdminAccountsResponse> GetAccountsAsync(GetAdminAccountsRequest request, CancellationToken cancellationToken);
    Task<AdminAccountDetailsResponse?> GetAccountDetailsAsync(int userId, CancellationToken cancellationToken);
    Task<AdminManagementOperationResult<AdminModerationActionResponse>> ReviewMerchantVerificationAsync(
        int adminUserId, int merchantId, ReviewMerchantVerificationRequest request, CancellationToken cancellationToken);
    Task<AdminManagementOperationResult<AdminModerationActionResponse>> ChangeAccountStatusAsync(
        int adminUserId, int targetUserId, ChangeAccountStatusRequest request, CancellationToken cancellationToken);
}
