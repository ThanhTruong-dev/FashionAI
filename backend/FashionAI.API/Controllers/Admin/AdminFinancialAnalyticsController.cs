using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Admin.Financial;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers.Admin;

[ApiController]
[Route("api/v1/admin/financial-analytics")]
[Authorize(Roles = "Admin")]
public sealed class AdminFinancialAnalyticsController(IAdminFinancialAnalyticsService analyticsService) : ControllerBase
{
    [HttpGet]
    [ProducesResponseType(typeof(ApiResponse<AdminFinancialAnalyticsResponse>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<AdminFinancialAnalyticsResponse>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<AdminFinancialAnalyticsResponse>), StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(typeof(ApiResponse<AdminFinancialAnalyticsResponse>), StatusCodes.Status403Forbidden)]
    public async Task<ActionResult<ApiResponse<AdminFinancialAnalyticsResponse>>> GetAnalytics(
        [FromQuery] GetAdminFinancialAnalyticsRequest request,
        CancellationToken cancellationToken)
    {
        var response = await analyticsService.GetAsync(request, cancellationToken);
        return Ok(ApiResponse<AdminFinancialAnalyticsResponse>.Ok(response, "Financial analytics loaded."));
    }

    [HttpPost("export")]
    [ProducesResponseType(typeof(ApiResponse<ExportAdminFinancialReportResponse>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<ExportAdminFinancialReportResponse>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<ExportAdminFinancialReportResponse>), StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(typeof(ApiResponse<ExportAdminFinancialReportResponse>), StatusCodes.Status403Forbidden)]
    public async Task<ActionResult<ApiResponse<ExportAdminFinancialReportResponse>>> ExportReport(
        [FromBody] ExportAdminFinancialReportRequest request,
        CancellationToken cancellationToken)
    {
        var response = await analyticsService.ExportAsync(request, cancellationToken);
        return Ok(ApiResponse<ExportAdminFinancialReportResponse>.Ok(response, "CSV report generated."));
    }
}
