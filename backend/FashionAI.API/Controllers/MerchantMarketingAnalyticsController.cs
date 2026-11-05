using System.Security.Claims;
using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Analytics;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers;

[ApiController]
[Route("api/v1/merchants/analytics")]
[Authorize(Roles = "Merchant")]
public sealed class MerchantMarketingAnalyticsController(IMerchantMarketingAnalyticsService analyticsService) : ControllerBase
{
    [HttpGet("marketing")]
    [ProducesResponseType(typeof(ApiResponse<MerchantMarketingAnalyticsResponse>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<MerchantMarketingAnalyticsResponse>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<MerchantMarketingAnalyticsResponse>), StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(typeof(ApiResponse<MerchantMarketingAnalyticsResponse>), StatusCodes.Status403Forbidden)]
    public async Task<ActionResult<ApiResponse<MerchantMarketingAnalyticsResponse>>> GetMarketingAnalytics(
        [FromQuery] GetMerchantMarketingAnalyticsRequest request,
        CancellationToken cancellationToken)
    {
        if (!TryGetUserId(out var userId))
            return Unauthorized(ApiResponse<MerchantMarketingAnalyticsResponse>.Fail(
                "The authenticated token does not contain a valid user ID.", ["Missing or invalid UserId claim."]));

        var result = await analyticsService.GetAsync(userId, request, cancellationToken);
        if (result is null)
            return StatusCode(StatusCodes.Status403Forbidden,
                ApiResponse<MerchantMarketingAnalyticsResponse>.Fail(
                    "No merchant profile is associated with this account.", ["Merchant profile not found."]));

        return Ok(ApiResponse<MerchantMarketingAnalyticsResponse>.Ok(result, "Marketing analytics loaded."));
    }

    [HttpPost("marketing/export")]
    [ProducesResponseType(typeof(ApiResponse<ExportMerchantMarketingReportResponse>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<ExportMerchantMarketingReportResponse>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<ExportMerchantMarketingReportResponse>), StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(typeof(ApiResponse<ExportMerchantMarketingReportResponse>), StatusCodes.Status403Forbidden)]
    public async Task<ActionResult<ApiResponse<ExportMerchantMarketingReportResponse>>> ExportMarketingReport(
        [FromBody] ExportMerchantMarketingReportRequest request,
        CancellationToken cancellationToken)
    {
        if (!TryGetUserId(out var userId))
            return Unauthorized(ApiResponse<ExportMerchantMarketingReportResponse>.Fail(
                "The authenticated token does not contain a valid user ID.", ["Missing or invalid UserId claim."]));

        var result = await analyticsService.ExportAsync(userId, request, cancellationToken);
        if (result is null)
            return StatusCode(StatusCodes.Status403Forbidden,
                ApiResponse<ExportMerchantMarketingReportResponse>.Fail(
                    "No merchant profile is associated with this account.", ["Merchant profile not found."]));

        return Ok(ApiResponse<ExportMerchantMarketingReportResponse>.Ok(result, "CSV report generated."));
    }

    private bool TryGetUserId(out int userId)
    {
        var claim = User.FindFirst("user_id")?.Value ?? User.FindFirst("UserId")?.Value ?? User.FindFirst(ClaimTypes.NameIdentifier)?.Value;
        return int.TryParse(claim, out userId);
    }
}
