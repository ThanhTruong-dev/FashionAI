using System.Security.Claims;
using FashionAI.Core.DTOs;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers;

[ApiController]
[Authorize]
[Route("api/v1/users/me")]
public sealed class AccountController(IAccountManagementService accountService) : ControllerBase
{
    [HttpGet]
    [ProducesResponseType(typeof(ApiResponse<UserProfileDto>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetProfile(CancellationToken cancellationToken)
    {
        if (!TryGetIdentity(out var userId, out _)) return Unauthorized(ApiResponse<UserProfileDto>.Fail("Phiên đăng nhập không hợp lệ."));
        return ToActionResult(await accountService.GetProfileAsync(userId, cancellationToken));
    }

    [HttpPut("profile")]
    [ProducesResponseType(typeof(ApiResponse<UserProfileDto>), StatusCodes.Status200OK)]
    public async Task<IActionResult> UpdateProfile([FromBody] UpdateProfileDto request, CancellationToken cancellationToken)
    {
        if (!TryGetIdentity(out var userId, out _)) return Unauthorized(ApiResponse<UserProfileDto>.Fail("Phiên đăng nhập không hợp lệ."));
        return ToActionResult(await accountService.UpdateProfileAsync(userId, request, cancellationToken));
    }

    [HttpPut("email")]
    [ProducesResponseType(typeof(ApiResponse<UserProfileDto>), StatusCodes.Status200OK)]
    public async Task<IActionResult> UpdateEmail([FromBody] UpdateEmailDto request, CancellationToken cancellationToken)
    {
        if (!TryGetIdentity(out var userId, out _)) return Unauthorized(ApiResponse<UserProfileDto>.Fail("Phiên đăng nhập không hợp lệ."));
        return ToActionResult(await accountService.UpdateEmailAsync(userId, request, cancellationToken));
    }

    [HttpPut("privacy")]
    [ProducesResponseType(typeof(ApiResponse<UserProfileDto>), StatusCodes.Status200OK)]
    public async Task<IActionResult> UpdatePrivacy([FromBody] UpdatePrivacySettingsDto request, CancellationToken cancellationToken)
    {
        if (!TryGetIdentity(out var userId, out _)) return Unauthorized(ApiResponse<UserProfileDto>.Fail("Phiên đăng nhập không hợp lệ."));
        return ToActionResult(await accountService.UpdatePrivacyAsync(userId, request, cancellationToken));
    }

    [HttpPut("password")]
    [ProducesResponseType(typeof(ApiResponse<bool>), StatusCodes.Status200OK)]
    public async Task<IActionResult> ChangePassword([FromBody] ChangePasswordDto request, CancellationToken cancellationToken)
    {
        if (!TryGetIdentity(out var userId, out _)) return Unauthorized(ApiResponse<bool>.Fail("Phiên đăng nhập không hợp lệ."));
        return ToActionResult(await accountService.ChangePasswordAsync(userId, request, cancellationToken));
    }

    [HttpGet("security")]
    [ProducesResponseType(typeof(ApiResponse<AccountSecurityDto>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetSecurity(CancellationToken cancellationToken)
    {
        if (!TryGetIdentity(out var userId, out var sessionId)) return Unauthorized(ApiResponse<AccountSecurityDto>.Fail("Phiên đăng nhập không hợp lệ."));
        return ToActionResult(await accountService.GetSecurityAsync(userId, sessionId, cancellationToken));
    }

    [HttpGet("sessions")]
    [ProducesResponseType(typeof(ApiResponse<IReadOnlyList<LoginSessionDto>>), StatusCodes.Status200OK)]
    public async Task<IActionResult> GetSessions(CancellationToken cancellationToken)
    {
        if (!TryGetIdentity(out var userId, out var sessionId)) return Unauthorized(ApiResponse<IReadOnlyList<LoginSessionDto>>.Fail("Phiên đăng nhập không hợp lệ."));
        return ToActionResult(await accountService.GetSessionsAsync(userId, sessionId, cancellationToken));
    }

    [HttpPost("sessions/logout-others")]
    [ProducesResponseType(typeof(ApiResponse<int>), StatusCodes.Status200OK)]
    public async Task<IActionResult> LogoutOtherSessions(CancellationToken cancellationToken)
    {
        if (!TryGetIdentity(out var userId, out var sessionId)) return Unauthorized(ApiResponse<int>.Fail("Phiên đăng nhập không hợp lệ."));
        return ToActionResult(await accountService.LogoutOtherSessionsAsync(userId, sessionId, cancellationToken));
    }

    [HttpPost("data-export")]
    [ProducesResponseType(typeof(ApiResponse<DataExportResponseDto>), StatusCodes.Status202Accepted)]
    public async Task<IActionResult> RequestDataExport([FromBody] RequestDataExportDto request, CancellationToken cancellationToken)
    {
        if (!TryGetIdentity(out var userId, out _)) return Unauthorized(ApiResponse<DataExportResponseDto>.Fail("Phiên đăng nhập không hợp lệ."));
        return ToActionResult(await accountService.RequestDataExportAsync(userId, request, cancellationToken));
    }

    [HttpPost("deletion-request")]
    [ProducesResponseType(typeof(ApiResponse<DeleteAccountResponseDto>), StatusCodes.Status202Accepted)]
    public async Task<IActionResult> RequestDeletion([FromBody] DeleteAccountDto request, CancellationToken cancellationToken)
    {
        if (!TryGetIdentity(out var userId, out _)) return Unauthorized(ApiResponse<DeleteAccountResponseDto>.Fail("Phiên đăng nhập không hợp lệ."));
        return ToActionResult(await accountService.RequestDeletionAsync(userId, request, cancellationToken));
    }

    private bool TryGetIdentity(out Guid userId, out Guid sessionId)
    {
        var hasUserId = Guid.TryParse(User.FindFirstValue("UserId"), out userId);
        var hasSessionId = Guid.TryParse(User.FindFirstValue("SessionId"), out sessionId);
        return hasUserId && hasSessionId;
    }

    private IActionResult ToActionResult<T>(AccountOperationResult<T> result)
    {
        var response = result.Data is null
            ? ApiResponse<T>.Fail(result.Message, result.Errors)
            : ApiResponse<T>.Ok(result.Data, result.Message);
        return StatusCode(result.StatusCode, response);
    }
}
