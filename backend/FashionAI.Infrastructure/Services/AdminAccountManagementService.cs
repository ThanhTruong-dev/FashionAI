using FashionAI.Core.DTOs.Admin;
using FashionAI.Core.Interfaces;

namespace FashionAI.Infrastructure.Services;

public sealed class AdminAccountManagementService(IAdminAccountManagementRepository repository) : IAdminAccountManagementService
{
    public Task<AdminAccountsResponse> GetAccountsAsync(GetAdminAccountsRequest request, CancellationToken cancellationToken, int? actorUserId = null) =>
        repository.GetAccountsAsync(request, cancellationToken, actorUserId);

    public Task<AdminAccountDetailsResponse?> GetAccountDetailsAsync(int userId, CancellationToken cancellationToken) =>
        repository.GetAccountDetailsAsync(userId, cancellationToken);

    public Task<AdminManagementOperationResult<AdminModerationActionResponse>> ReviewMerchantVerificationAsync(
        int adminUserId,
        int merchantId,
        ReviewMerchantVerificationRequest request,
        CancellationToken cancellationToken) =>
        repository.ReviewMerchantVerificationAsync(adminUserId, merchantId, request, cancellationToken);

    public async Task<AdminManagementOperationResult<AdminModerationActionResponse>> ChangeAccountStatusAsync(
        int adminUserId,
        int targetUserId,
        ChangeAccountStatusRequest request,
        CancellationToken cancellationToken)
    {
        if (!request.Confirmed)
            return new AdminManagementOperationResult<AdminModerationActionResponse>(
                null, "Confirm the account status change before submitting.", AdminManagementError.Conflict);

        return await repository.ChangeAccountStatusAsync(adminUserId, targetUserId, request, cancellationToken);
    }

    public Task<AdminManagementOperationResult<AdminAccountListItemDto>> CreateAdminAccountAsync(
        int actorUserId,
        CreateAdminAccountRequest request,
        CancellationToken cancellationToken) =>
        repository.CreateAdminAccountAsync(actorUserId, request, cancellationToken);

    public Task<AdminManagementOperationResult<AdminModerationActionResponse>> DeleteAdminAccountAsync(
        int actorUserId,
        int targetUserId,
        CancellationToken cancellationToken) =>
        repository.DeleteAdminAccountAsync(actorUserId, targetUserId, cancellationToken);
}
