using FashionAI.API.Authorization;
using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Admin;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers.Admin;

[ApiController]
[Authorize(Roles = "Admin")]
[Route("api/v1/admin/reports")]
public sealed class AdminReportsController(IAdminReportService reportService) : ControllerBase
{
    [HttpGet]
    [ProducesResponseType(typeof(ApiResponse<PagedAdminReportsResponse>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<PagedAdminReportsResponse>), StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(typeof(ApiResponse<PagedAdminReportsResponse>), StatusCodes.Status403Forbidden)]
    public async Task<IActionResult> GetReports(
        [FromQuery] int page = 1,
        [FromQuery(Name = "page_size")] int pageSize = 20,
        [FromQuery] string? status = null,
        CancellationToken cancellationToken = default)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var adminId))
            return Unauthorized(ApiResponse<PagedAdminReportsResponse>.Fail("Invalid admin identity."));

        try
        {
            var result = await reportService.GetReportsAsync(adminId, page, pageSize, status, cancellationToken);
            return Ok(ApiResponse<PagedAdminReportsResponse>.Ok(result, "Reports retrieved."));
        }
        catch (UnauthorizedAccessException ex)
        {
            return StatusCode(StatusCodes.Status403Forbidden, ApiResponse<PagedAdminReportsResponse>.Fail(ex.Message));
        }
    }

    [HttpGet("{reportId:int}")]
    [ProducesResponseType(typeof(ApiResponse<AdminReportDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<AdminReportDto>), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> GetById(int reportId, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var adminId))
            return Unauthorized(ApiResponse<AdminReportDto>.Fail("Invalid admin identity."));

        try
        {
            var report = await reportService.GetReportByIdAsync(adminId, reportId, cancellationToken);
            if (report is null)
                return NotFound(ApiResponse<AdminReportDto>.Fail("Báo cáo không tồn tại."));

            return Ok(ApiResponse<AdminReportDto>.Ok(report, "Report details retrieved."));
        }
        catch (UnauthorizedAccessException ex)
        {
            return StatusCode(StatusCodes.Status403Forbidden, ApiResponse<AdminReportDto>.Fail(ex.Message));
        }
    }

    [HttpPatch("{reportId:int}/resolve")]
    [ProducesResponseType(typeof(ApiResponse<AdminReportDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<AdminReportDto>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<AdminReportDto>), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> Resolve(int reportId, [FromBody] ResolveReportRequest request, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var adminId))
            return Unauthorized(ApiResponse<AdminReportDto>.Fail("Invalid admin identity."));

        try
        {
            var report = await reportService.ResolveReportAsync(adminId, reportId, request, cancellationToken);
            if (report is null)
                return NotFound(ApiResponse<AdminReportDto>.Fail("Báo cáo không tồn tại."));

            return Ok(ApiResponse<AdminReportDto>.Ok(report, "Report resolved."));
        }
        catch (ArgumentException ex)
        {
            return BadRequest(ApiResponse<AdminReportDto>.Fail(ex.Message));
        }
        catch (UnauthorizedAccessException ex)
        {
            return StatusCode(StatusCodes.Status403Forbidden, ApiResponse<AdminReportDto>.Fail(ex.Message));
        }
    }
}

