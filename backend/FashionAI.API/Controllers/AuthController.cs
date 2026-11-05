using FashionAI.Core.Abstractions;
using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Auth;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.RateLimiting;

namespace FashionAI.API.Controllers;

[ApiController]
[Route("api/v1/auth")]
public sealed class AuthController(IPasswordResetService passwordResetService) : ControllerBase
{
    [HttpPost("forgot-password")]
    [AllowAnonymous]
    [EnableRateLimiting("forgot-password")]
    public async Task<IActionResult> ForgotPassword([FromBody] ForgotPasswordRequest request, CancellationToken cancellationToken)
    {
        try
        {
            var response = await passwordResetService.ForgotPasswordAsync(request.Email, cancellationToken);
            return Ok(ApiResponse<ForgotPasswordResponse>.Ok(response, response.Message));
        }
        catch (PasswordResetEmailQueueUnavailableException)
        {
            return StatusCode(StatusCodes.Status503ServiceUnavailable,
                ApiResponse<ForgotPasswordResponse>.Fail("Password reset is temporarily unavailable.", "Please try again later."));
        }
    }

    [HttpPost("reset-password")]
    [AllowAnonymous]
    public async Task<IActionResult> ResetPassword([FromBody] ResetPasswordRequest request, CancellationToken cancellationToken)
    {
        try
        {
            var response = await passwordResetService.ResetPasswordAsync(request.Token, request.NewPassword, cancellationToken);
            return response is null
                ? BadRequest(ApiResponse<ResetPasswordResponse>.Fail("Password reset failed.", "The reset token is invalid, expired, or has already been used."))
                : Ok(ApiResponse<ResetPasswordResponse>.Ok(response, response.Message));
        }
        catch (PasswordResetValidationException exception)
        {
            return BadRequest(ApiResponse<ResetPasswordResponse>.Fail("Invalid password.", exception.Message));
        }
    }
}
