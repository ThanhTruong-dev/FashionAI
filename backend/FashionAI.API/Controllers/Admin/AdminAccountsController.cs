using System.Security.Claims;
using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Admin;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers.Admin;

[ApiController]
[Route("api/v1/admin")]
[Authorize(Roles = "Admin")]
public sealed class AdminAccountsController(IAdminAccountManagementService adminService) : ControllerBase
{
    [HttpGet("accounts")]
    [ProducesResponseType(typeof(ApiResponse<AdminAccountsResponse>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<AdminAccountsResponse>), StatusCodes.Status400BadRequest)]
    public async Task<ActionResult<ApiResponse<AdminAccountsResponse>>> GetAccounts(
        [FromQuery] GetAdminAccountsRequest request,
        CancellationToken cancellationToken)
    {
        int? actorUserId = AuthenticatedUserResolver.TryGetUserId(User, out var resolvedId) ? resolvedId : null;
        var response = await adminService.GetAccountsAsync(request, cancellationToken, actorUserId);
        return Ok(ApiResponse<AdminAccountsResponse>.Ok(response, "Accounts loaded."));
    }

    [HttpGet("accounts/{userId:int}")]
    [ProducesResponseType(typeof(ApiResponse<AdminAccountDetailsResponse>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<AdminAccountDetailsResponse>), StatusCodes.Status404NotFound)]
    public async Task<ActionResult<ApiResponse<AdminAccountDetailsResponse>>> GetAccountDetails(
        int userId,
        CancellationToken cancellationToken)
    {
        var response = await adminService.GetAccountDetailsAsync(userId, cancellationToken);
        if (response is null)
            return NotFound(ApiResponse<AdminAccountDetailsResponse>.Fail("Account not found.", ["Account not found."]));

        return Ok(ApiResponse<AdminAccountDetailsResponse>.Ok(response, "Account details loaded."));
    }

    [HttpPost("merchants/{merchantId:int}/verification-review")]
    [ProducesResponseType(typeof(ApiResponse<AdminModerationActionResponse>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<AdminModerationActionResponse>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<AdminModerationActionResponse>), StatusCodes.Status403Forbidden)]
    [ProducesResponseType(typeof(ApiResponse<AdminModerationActionResponse>), StatusCodes.Status404NotFound)]
    [ProducesResponseType(typeof(ApiResponse<AdminModerationActionResponse>), StatusCodes.Status409Conflict)]
    public async Task<ActionResult<ApiResponse<AdminModerationActionResponse>>> ReviewMerchantVerification(
        int merchantId,
        [FromBody] ReviewMerchantVerificationRequest request,
        CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var adminUserId))
            return Unauthorized(ApiResponse<AdminModerationActionResponse>.Fail(
                "The authenticated token does not contain a valid user ID.", ["Missing or invalid UserId claim."]));

        var result = await adminService.ReviewMerchantVerificationAsync(adminUserId, merchantId, request, cancellationToken);
        if (!result.IsSuccess) return MapFailure(result);

        return Ok(ApiResponse<AdminModerationActionResponse>.Ok(result.Data!, "Merchant verification reviewed."));
    }

    [HttpPut("accounts/{userId:int}/status")]
    [ProducesResponseType(typeof(ApiResponse<AdminModerationActionResponse>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<AdminModerationActionResponse>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<AdminModerationActionResponse>), StatusCodes.Status403Forbidden)]
    [ProducesResponseType(typeof(ApiResponse<AdminModerationActionResponse>), StatusCodes.Status404NotFound)]
    [ProducesResponseType(typeof(ApiResponse<AdminModerationActionResponse>), StatusCodes.Status409Conflict)]
    public async Task<ActionResult<ApiResponse<AdminModerationActionResponse>>> ChangeAccountStatus(
        int userId,
        [FromBody] ChangeAccountStatusRequest request,
        CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var adminUserId))
            return Unauthorized(ApiResponse<AdminModerationActionResponse>.Fail(
                "The authenticated token does not contain a valid user ID.", ["Missing or invalid UserId claim."]));

        var result = await adminService.ChangeAccountStatusAsync(adminUserId, userId, request, cancellationToken);
        if (!result.IsSuccess) return MapFailure(result);

        return Ok(ApiResponse<AdminModerationActionResponse>.Ok(result.Data!, "Account status updated."));
    }

    [HttpPost("accounts/admins")]
    [ProducesResponseType(typeof(ApiResponse<AdminAccountListItemDto>), StatusCodes.Status201Created)]
    [ProducesResponseType(typeof(ApiResponse<AdminAccountListItemDto>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<AdminAccountListItemDto>), StatusCodes.Status403Forbidden)]
    [ProducesResponseType(typeof(ApiResponse<AdminAccountListItemDto>), StatusCodes.Status409Conflict)]
    public async Task<ActionResult<ApiResponse<AdminAccountListItemDto>>> CreateAdminAccount(
        [FromBody] CreateAdminAccountRequest request,
        CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var actorUserId))
            return Unauthorized(ApiResponse<AdminAccountListItemDto>.Fail(
                "Phiên đăng nhập không hợp lệ.", ["Missing or invalid UserId claim."]));

        var result = await adminService.CreateAdminAccountAsync(actorUserId, request, cancellationToken);
        if (!result.IsSuccess) return MapFailure(result);

        return StatusCode(StatusCodes.Status201Created,
            ApiResponse<AdminAccountListItemDto>.Ok(result.Data!, "Đã tạo tài khoản Admin mới."));
    }

    [HttpDelete("accounts/admins/{userId:int}")]
    [ProducesResponseType(typeof(ApiResponse<AdminModerationActionResponse>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<AdminModerationActionResponse>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<AdminModerationActionResponse>), StatusCodes.Status403Forbidden)]
    [ProducesResponseType(typeof(ApiResponse<AdminModerationActionResponse>), StatusCodes.Status404NotFound)]
    public async Task<ActionResult<ApiResponse<AdminModerationActionResponse>>> DeleteAdminAccount(
        int userId,
        CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var actorUserId))
            return Unauthorized(ApiResponse<AdminModerationActionResponse>.Fail(
                "Phiên đăng nhập không hợp lệ.", ["Missing or invalid UserId claim."]));

        var result = await adminService.DeleteAdminAccountAsync(actorUserId, userId, cancellationToken);
        if (!result.IsSuccess) return MapFailure(result);

        return Ok(ApiResponse<AdminModerationActionResponse>.Ok(result.Data!, "Đã xóa tài khoản Admin."));
    }


    private ActionResult<ApiResponse<T>> MapFailure<T>(
        AdminManagementOperationResult<T> result)
    {
        var message = result.Error ?? "Thao tác quản trị không thể thực hiện.";
        var response = ApiResponse<T>.Fail(message, [message]);
        return result.ErrorType switch
        {
            AdminManagementError.NotFound => NotFound(response),
            AdminManagementError.Conflict => Conflict(response),
            AdminManagementError.Forbidden => StatusCode(StatusCodes.Status403Forbidden, response),
            _ => BadRequest(response)
        };
    }
}
