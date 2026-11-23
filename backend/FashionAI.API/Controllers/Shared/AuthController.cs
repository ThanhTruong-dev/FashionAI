using System.ComponentModel.DataAnnotations;
using System.Net.Mail;
using FashionAI.Core.Abstractions;
using FashionAI.Core.DTOs.Auth;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.RateLimiting;
using FashionAI.Core.DTOs;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers.Shared;

[ApiController]
[Route("api/v1/auth")]
public sealed class AuthController(
    IAuthService authService,
    IPasswordResetService passwordResetService,
    IRegistrationEmailOtpService registrationEmailOtpService) : ControllerBase
{
    [HttpPost("login")]
    [AllowAnonymous]
    [EnableRateLimiting("login")]
    [ProducesResponseType(typeof(ApiResponse<LoginResponse>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<LoginResponse>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<LoginResponse>), StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(typeof(ApiResponse<LoginResponse>), StatusCodes.Status403Forbidden)]
    public async Task<IActionResult> Login([FromBody] LoginRequest? request, CancellationToken cancellationToken)
    {
        if (request is null)
        {
            return BadRequest(ApiResponse<LoginResponse>.Fail("Dữ liệu đăng nhập không hợp lệ.",
                new Dictionary<string, string[]> { ["request"] = ["Vui lòng gửi thông tin đăng nhập."] }));
        }

        var validationResults = new List<ValidationResult>();
        var isValid = Validator.TryValidateObject(request, new ValidationContext(request), validationResults, validateAllProperties: true);
        if (!isValid)
        {
            var errors = validationResults
                .SelectMany(result => (result.MemberNames.DefaultIfEmpty("request")).Select(member => (member, result.ErrorMessage ?? "Giá trị không hợp lệ.")))
                .GroupBy(error => error.member)
                .ToDictionary(group => group.Key, group => group.Select(error => error.Item2).ToArray());
            return BadRequest(ApiResponse<LoginResponse>.Fail("Vui lòng kiểm tra lại thông tin đăng nhập.", errors));
        }

        var result = await authService.LoginAsync(request, BuildSessionContext(), cancellationToken);
        var response = result.Data is null
            ? ApiResponse<LoginResponse>.Fail(result.Message)
            : ApiResponse<LoginResponse>.Ok(result.Data, result.Message);
        return StatusCode(result.StatusCode, response);
    }

    [HttpPost("refresh")]
    [AllowAnonymous]
    [EnableRateLimiting("refresh")]
    [ProducesResponseType(typeof(ApiResponse<LoginResponse>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<LoginResponse>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<LoginResponse>), StatusCodes.Status401Unauthorized)]
    public async Task<IActionResult> Refresh([FromBody] RefreshRequest? request, CancellationToken cancellationToken)
    {
        if (request is null || string.IsNullOrWhiteSpace(request.RefreshToken) || request.RefreshToken.Length > 8192)
        {
            return BadRequest(ApiResponse<LoginResponse>.Fail("Refresh token không hợp lệ."));
        }

        var result = await authService.RefreshAsync(request, cancellationToken);
        var response = result.Data is null
            ? ApiResponse<LoginResponse>.Fail(result.Message)
            : ApiResponse<LoginResponse>.Ok(result.Data, result.Message);
        return StatusCode(result.StatusCode, response);
    }

    [HttpPost("logout")]
    [AllowAnonymous]
    [EnableRateLimiting("logout")]
    public async Task<IActionResult> Logout([FromBody] RefreshRequest? request, CancellationToken cancellationToken)
    {
        if (request is null || !await authService.LogoutAsync(request, cancellationToken))
            return Unauthorized(ApiResponse<object?>.Fail("Phiên đăng nhập không còn hoạt động."));

        return Ok(ApiResponse<object?>.Ok(new { }, "Đã đăng xuất."));
    }

    [HttpPost("google")]
    [AllowAnonymous]
    [EnableRateLimiting("google-login")]
    [ProducesResponseType(typeof(ApiResponse<LoginResponse>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<LoginResponse>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<LoginResponse>), StatusCodes.Status401Unauthorized)]
    public async Task<IActionResult> LoginWithGoogle([FromBody] GoogleLoginRequest? request, CancellationToken cancellationToken)
    {
        if (request is null)
        {
            return BadRequest(ApiResponse<LoginResponse>.Fail("Dữ liệu đăng nhập Google không hợp lệ.",
                new Dictionary<string, string[]> { ["request"] = ["Vui lòng gửi ID token từ Google."] }));
        }

        var validationResults = new List<ValidationResult>();
        if (!Validator.TryValidateObject(request, new ValidationContext(request), validationResults, validateAllProperties: true))
        {
            var errors = validationResults
                .SelectMany(result => (result.MemberNames.DefaultIfEmpty("request")).Select(member => (member, result.ErrorMessage ?? "Giá trị không hợp lệ.")))
                .GroupBy(error => error.member)
                .ToDictionary(group => group.Key, group => group.Select(error => error.Item2).ToArray());
            return BadRequest(ApiResponse<LoginResponse>.Fail("Vui lòng kiểm tra lại dữ liệu đăng nhập Google.", errors));
        }

        var result = await authService.LoginWithGoogleAsync(request, BuildSessionContext(), cancellationToken);
        var response = result.Data is null
            ? ApiResponse<LoginResponse>.Fail(result.Message)
            : ApiResponse<LoginResponse>.Ok(result.Data, result.Message);
        return StatusCode(result.StatusCode, response);
    }

    private LoginSessionContext BuildSessionContext()
    {
        var userAgent = Request.Headers["User-Agent"].ToString();
        var browser = userAgent.Contains("Edg/", StringComparison.OrdinalIgnoreCase) ? "Edge"
            : userAgent.Contains("Firefox/", StringComparison.OrdinalIgnoreCase) ? "Firefox"
            : userAgent.Contains("Chrome/", StringComparison.OrdinalIgnoreCase) ? "Chrome"
            : userAgent.Contains("Safari/", StringComparison.OrdinalIgnoreCase) ? "Safari"
            : "Unknown";
        var operatingSystem = userAgent.Contains("Windows", StringComparison.OrdinalIgnoreCase) ? "Windows"
            : userAgent.Contains("Android", StringComparison.OrdinalIgnoreCase) ? "Android"
            : userAgent.Contains("iPhone", StringComparison.OrdinalIgnoreCase) || userAgent.Contains("iPad", StringComparison.OrdinalIgnoreCase) ? "iOS"
            : userAgent.Contains("Mac OS", StringComparison.OrdinalIgnoreCase) ? "macOS"
            : userAgent.Contains("Linux", StringComparison.OrdinalIgnoreCase) ? "Linux"
            : "Unknown";
        var deviceName = userAgent.Contains("Mobile", StringComparison.OrdinalIgnoreCase) || operatingSystem is "Android" or "iOS"
            ? "Mobile device"
            : operatingSystem == "Unknown" ? "Unknown device" : "Desktop device";
        var ipAddress = HttpContext.Connection.RemoteIpAddress?.ToString() ?? "Unknown";

        return new LoginSessionContext(deviceName, browser, operatingSystem, "Unknown", ipAddress);
    }

    [HttpPost("register/send-otp")]
    [AllowAnonymous]
    [EnableRateLimiting("register-otp")]
    [ProducesResponseType(typeof(ApiResponse<SendRegistrationOtpResponse>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<SendRegistrationOtpResponse>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<SendRegistrationOtpResponse>), StatusCodes.Status409Conflict)]
    [ProducesResponseType(typeof(ApiResponse<SendRegistrationOtpResponse>), StatusCodes.Status429TooManyRequests)]
    [ProducesResponseType(typeof(ApiResponse<SendRegistrationOtpResponse>), StatusCodes.Status503ServiceUnavailable)]
    public async Task<IActionResult> SendRegistrationOtp([FromBody] SendRegistrationOtpRequest? request, CancellationToken cancellationToken)
    {
        if (request is null)
        {
            return BadRequest(ApiResponse<SendRegistrationOtpResponse>.Fail("Dữ liệu gửi mã OTP không hợp lệ.",
                new Dictionary<string, string[]> { ["email"] = ["Vui lòng nhập địa chỉ email."] }));
        }

        var validationResults = new List<ValidationResult>();
        if (!Validator.TryValidateObject(request, new ValidationContext(request), validationResults, validateAllProperties: true))
        {
            var errors = validationResults
                .SelectMany(result => (result.MemberNames.DefaultIfEmpty("email")).Select(member => (member, result.ErrorMessage ?? "Giá trị không hợp lệ.")))
                .GroupBy(error => error.member)
                .ToDictionary(group => group.Key, group => group.Select(error => error.Item2).ToArray());
            return BadRequest(ApiResponse<SendRegistrationOtpResponse>.Fail("Vui lòng nhập địa chỉ email hợp lệ.", errors));
        }

        try
        {
            var result = await registrationEmailOtpService.SendOtpAsync(request, cancellationToken);
            var response = result.Data is null
                ? ApiResponse<SendRegistrationOtpResponse>.Fail(result.Message, result.Errors)
                : ApiResponse<SendRegistrationOtpResponse>.Ok(result.Data, result.Message);
            return StatusCode(result.StatusCode, response);
        }
        catch (Exception exception) when (exception is InvalidOperationException or SmtpException)
        {
            return StatusCode(StatusCodes.Status503ServiceUnavailable,
                ApiResponse<SendRegistrationOtpResponse>.Fail("Không thể gửi mã OTP qua email lúc này. Vui lòng thử lại sau.", exception.Message));
        }
    }

    [HttpPost("register/verify-otp")]
    [AllowAnonymous]
    [EnableRateLimiting("register-otp")]
    [ProducesResponseType(typeof(ApiResponse<VerifyRegistrationOtpResponse>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<VerifyRegistrationOtpResponse>), StatusCodes.Status400BadRequest)]
    public IActionResult VerifyRegistrationOtp([FromBody] VerifyRegistrationOtpRequest? request)
    {
        if (request is null)
        {
            return BadRequest(ApiResponse<VerifyRegistrationOtpResponse>.Fail("Dữ liệu xác minh OTP không hợp lệ.",
                new Dictionary<string, string[]> { ["emailOtp"] = ["Vui lòng nhập email và mã OTP 6 chữ số."] }));
        }

        var validationResults = new List<ValidationResult>();
        if (!Validator.TryValidateObject(request, new ValidationContext(request), validationResults, validateAllProperties: true))
        {
            var errors = validationResults
                .SelectMany(result => (result.MemberNames.DefaultIfEmpty("emailOtp")).Select(member => (member, result.ErrorMessage ?? "Giá trị không hợp lệ.")))
                .GroupBy(error => error.member)
                .ToDictionary(group => group.Key, group => group.Select(error => error.Item2).ToArray());
            return BadRequest(ApiResponse<VerifyRegistrationOtpResponse>.Fail("Vui lòng kiểm tra lại email và mã OTP.", errors));
        }

        var result = registrationEmailOtpService.VerifyOtp(request);
        var response = result.Data is null
            ? ApiResponse<VerifyRegistrationOtpResponse>.Fail(result.Message, result.Errors)
            : ApiResponse<VerifyRegistrationOtpResponse>.Ok(result.Data, result.Message);
        return StatusCode(result.StatusCode, response);
    }

    [HttpPost("register")]
    [ProducesResponseType(typeof(ApiResponse<RegisterResponse>), StatusCodes.Status201Created)]
    [ProducesResponseType(typeof(ApiResponse<RegisterResponse>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<RegisterResponse>), StatusCodes.Status409Conflict)]
    public async Task<IActionResult> Register([FromBody] RegisterRequest? request, CancellationToken cancellationToken)
    {
        if (request is null)
        {
            return BadRequest(ApiResponse<RegisterResponse>.Fail("Dữ liệu đăng ký không hợp lệ.",
                new Dictionary<string, string[]> { ["request"] = ["Vui lòng gửi thông tin đăng ký."] }));
        }

        var validationResults = new List<ValidationResult>();
        var isValid = Validator.TryValidateObject(request, new ValidationContext(request), validationResults, validateAllProperties: true);
        if (!isValid)
        {
            var errors = validationResults
                .SelectMany(result => (result.MemberNames.DefaultIfEmpty("request")).Select(member => (member, result.ErrorMessage ?? "Giá trị không hợp lệ.")))
                .GroupBy(error => error.member)
                .ToDictionary(group => group.Key, group => group.Select(error => error.Item2).ToArray());
            return BadRequest(ApiResponse<RegisterResponse>.Fail("Vui lòng kiểm tra lại thông tin đăng ký.", errors));
        }

        var result = await authService.RegisterAsync(request, cancellationToken);
        var response = result.Data is null
            ? ApiResponse<RegisterResponse>.Fail(result.Message, result.Errors)
            : ApiResponse<RegisterResponse>.Ok(result.Data, result.Message);
        return StatusCode(result.StatusCode, response);
    }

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
        catch (Exception exception) when (exception is InvalidOperationException or SmtpException)
        {
            return StatusCode(StatusCodes.Status503ServiceUnavailable,
                ApiResponse<ForgotPasswordResponse>.Fail("Không thể gửi mã OTP.", exception.Message));
        }
        catch (PasswordResetValidationException exception)
        {
            return BadRequest(ApiResponse<ForgotPasswordResponse>.Fail(exception.Message));
        }
    }

    [HttpPost("verify-reset-otp")]
    [AllowAnonymous]
    [EnableRateLimiting("forgot-password")]
    public async Task<IActionResult> VerifyResetOtp([FromBody] VerifyResetOtpRequest request, CancellationToken cancellationToken)
    {
        var response = await passwordResetService.VerifyOtpAsync(request.Email, request.Otp, cancellationToken);
        return response is null
            ? BadRequest(ApiResponse<VerifyResetOtpResponse>.Fail("Mã OTP không hợp lệ hoặc đã hết hạn."))
            : Ok(ApiResponse<VerifyResetOtpResponse>.Ok(response, "Mã OTP đã được xác minh."));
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

    [HttpPost("/api/v1/password-reset/forgot-password")]
    [AllowAnonymous]
    [EnableRateLimiting("forgot-password")]
    public Task<IActionResult> PasswordResetForgotPassword([FromBody] ForgotPasswordRequestDto request, CancellationToken cancellationToken) =>
        ForgotPassword(new ForgotPasswordRequest { Email = request.Email }, cancellationToken);

    [HttpPost("/api/v1/password-reset/reset-password")]
    [AllowAnonymous]
    public async Task<IActionResult> PasswordResetResetPassword([FromBody] ResetPasswordRequestDto request, CancellationToken cancellationToken)
    {
        try
        {
            var response = await passwordResetService.ResetPasswordByOtpAsync(request.Email, request.Otp, request.NewPassword, cancellationToken);
            return response is null
                ? BadRequest(ApiResponse<ResetPasswordResponse>.Fail("Mã OTP không hợp lệ hoặc đã hết hạn."))
                : Ok(ApiResponse<ResetPasswordResponse>.Ok(response, response.Message));
        }
        catch (PasswordResetValidationException exception)
        {
            return BadRequest(ApiResponse<ResetPasswordResponse>.Fail("Mật khẩu không hợp lệ.", exception.Message));
        }
    }
}
