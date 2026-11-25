using FashionAI.API.Authorization;
using FashionAI.API.Services;
using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Auth;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.RateLimiting;
using Microsoft.Data.SqlClient;

namespace FashionAI.API.Controllers.Shared;

[ApiController]
[Route("api/v1")]
public sealed class OnboardingController(IIdentityOnboardingService service, ILogger<OnboardingController> logger) : ControllerBase
{
    // Keep onboarding's Google flow separate from the normal login endpoint
    // owned by AuthController at POST /api/v1/auth/google.
    [HttpPost("onboarding/google"), AllowAnonymous, EnableRateLimiting("login")]
    public Task<IActionResult> Google(GoogleSignInRequest request, CancellationToken cancellationToken) =>
        ExecuteAsync(async () => ToSession(await service.GoogleSignInAsync(request, SessionContext(), cancellationToken)));

    [HttpPost("auth/google/link"), Authorize]
    public Task<IActionResult> Link(GoogleSignInRequest request, CancellationToken cancellationToken) => ExecuteAsync(async () =>
    {
        if (!TryUser(out var userId)) return Unauthorized(ApiResponse<object>.Fail("Phiên đăng nhập không hợp lệ."));
        await service.LinkGoogleAsync(userId, request, cancellationToken);
        return Ok(ApiResponse<object>.Ok(new { linked = true }, "Đã liên kết Google."));
    });

    [HttpGet("users/me/merchant-registration/contract"), Authorize]
    public IActionResult Contract() => Ok(ApiResponse<MerchantContractDto>.Ok(service.GetContract(), "Đã tải thỏa thuận hợp tác."));

    [HttpGet("users/me/merchant-registration/contract/pdf"), AllowAnonymous]
    public IActionResult ContractPdf(
        [FromQuery] string? shopName = null,
        [FromQuery] string? legalName = null,
        [FromQuery] string? contactPhone = null,
        [FromQuery] bool download = false)
    {
        var contract = service.GetContract();
        var pdfBytes = MerchantContractPdfGenerator.Generate(contract, shopName, legalName, contactPhone);
        var fileName = $"thoa-thuan-hop-tac-nha-ban-hang-{contract.Version}.pdf";
        if (download)
        {
            return File(pdfBytes, "application/pdf", fileName);
        }

        Response.Headers.ContentDisposition = $"inline; filename=\"{fileName}\"";
        return File(pdfBytes, "application/pdf");
    }

    [HttpGet("users/me/merchant-registration"), Authorize]
    public Task<IActionResult> Status(CancellationToken cancellationToken) => ExecuteAsync(async () =>
    {
        if (!TryUser(out var userId)) return Unauthorized(ApiResponse<object>.Fail("Phiên đăng nhập không hợp lệ."));
        return Ok(ApiResponse<MerchantEnrollmentStatusDto>.Ok(await service.GetMerchantStatusAsync(userId, cancellationToken), "Đã tải trạng thái đăng ký."));
    });

    [HttpPost("users/me/merchant-registration"), Authorize]
    public Task<IActionResult> Enroll(MerchantEnrollmentRequest request, CancellationToken cancellationToken) => ExecuteAsync(async () =>
    {
        if (!TryUser(out var userId)) return Unauthorized(ApiResponse<object>.Fail("Phiên đăng nhập không hợp lệ."));
        return ToSession(await service.EnrollMerchantAsync(userId, request, SessionContext(), cancellationToken));
    });

    private bool TryUser(out Guid userId) => AuthenticatedUserResolver.TryGetPublicId(User, out userId);
    private LoginSessionContext SessionContext() => new("Web browser", "Web", "Unknown", "Unknown",
        HttpContext.Connection.RemoteIpAddress?.ToString() ?? "Unknown");
    private IActionResult ToSession(LoginResult result) => StatusCode(result.StatusCode, result.Data is null
        ? ApiResponse<LoginResponse>.Fail(result.Message) : ApiResponse<LoginResponse>.Ok(result.Data, result.Message));
    private async Task<IActionResult> ExecuteAsync(Func<Task<IActionResult>> action)
    {
        try { return await action(); }
        catch (OnboardingException error) { return StatusCode(error.StatusCode, ApiResponse<object>.Fail(error.Message)); }
        catch (SqlException error) when (error.Number == 208 &&
            (error.Message.Contains("ExternalLogins", StringComparison.OrdinalIgnoreCase) ||
             error.Message.Contains("MerchantAgreements", StringComparison.OrdinalIgnoreCase)))
        {
            logger.LogWarning(error, "Onboarding database migration has not been applied.");
            return StatusCode(503, ApiResponse<object>.Fail("Chức năng Google và đăng ký nhà bán hàng chưa được khởi tạo trong database. Cần áp dụng migration trước khi đăng ký."));
        }
    }
}
