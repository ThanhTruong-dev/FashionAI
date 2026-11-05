using System.Security.Claims;
using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Admin;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers;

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
        var response = await adminService.GetAccountsAsync(request, cancellationToken);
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
        if (!TryGetAdminUserId(out var adminUserId))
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
        if (!TryGetAdminUserId(out var adminUserId))
            return Unauthorized(ApiResponse<AdminModerationActionResponse>.Fail(
                "The authenticated token does not contain a valid user ID.", ["Missing or invalid UserId claim."]));

        var result = await adminService.ChangeAccountStatusAsync(adminUserId, userId, request, cancellationToken);
        if (!result.IsSuccess) return MapFailure(result);

        return Ok(ApiResponse<AdminModerationActionResponse>.Ok(result.Data!, "Account status updated."));
    }

    private bool TryGetAdminUserId(out int adminUserId)
    {
        var claim = User.FindFirst("user_id")?.Value ?? User.FindFirst("UserId")?.Value ?? User.FindFirst(ClaimTypes.NameIdentifier)?.Value;
        return int.TryParse(claim, out adminUserId);
    }

    private ActionResult<ApiResponse<AdminModerationActionResponse>> MapFailure(
        AdminManagementOperationResult<AdminModerationActionResponse> result)
    {
        var message = result.Error ?? "The moderation action could not be completed.";
        var response = ApiResponse<AdminModerationActionResponse>.Fail(message, [message]);
        return result.ErrorType switch
        {
            AdminManagementError.NotFound => NotFound(response),
            AdminManagementError.Conflict => Conflict(response),
            AdminManagementError.Forbidden => StatusCode(StatusCodes.Status403Forbidden, response),
            _ => BadRequest(response)
        };
    }
}
