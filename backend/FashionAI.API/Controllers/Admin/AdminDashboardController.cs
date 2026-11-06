using FashionAI.API.Authorization;
using FashionAI.Core.Contracts.Admin;
using FashionAI.Infrastructure.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Data.SqlClient;

namespace FashionAI.API.Controllers.Admin;

[ApiController]
[Authorize(Roles = "Admin")]
[Route("api/v1/admin")]
public sealed class AdminDashboardController(IAdminDashboardService adminService, ILogger<AdminDashboardService> logger) : ControllerBase
{
    [HttpGet("dashboard/overview", Name = "GetAdminDashboardOverview")]
    public async Task<IActionResult> GetDashboardOverview(CancellationToken cancellationToken)
    {
        var userId = AuthenticatedUserResolver.GetUserId(HttpContext);
        if (userId is null) return Unauthorized();
        if (!await AdminDashboardAuthorization.IsAdminAsync(HttpContext, userId.Value, adminService, cancellationToken))
            return StatusCode(403, ProblemDetails("forbidden", "Admin privileges required to access Admin Dashboard."));
        try { return Ok(await adminService.GetOverviewMetricsAsync(cancellationToken)); }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        { logger.LogError(ex, "Database failure while compiling Admin Dashboard overview metrics."); return StatusCode(503, ProblemDetails("dashboard_storage_unavailable", "Unable to load admin metrics from database. Please try again later.")); }
    }

    [HttpGet("overview", Name = "GetAdminOverviewAlias")]
    public Task<IActionResult> GetOverviewAlias(CancellationToken cancellationToken) => GetDashboardOverview(cancellationToken);

    [HttpGet("dashboard/charts", Name = "GetAdminDashboardCharts")]
    public Task<IActionResult> GetDashboardCharts([FromQuery] int? days = 7, [FromQuery(Name = "start_date")] string? startDate = null, [FromQuery(Name = "end_date")] string? endDate = null, CancellationToken cancellationToken = default) => GetCharts(days, startDate, endDate, cancellationToken);

    [HttpGet("charts", Name = "GetAdminChartsAlias")]
    public Task<IActionResult> GetChartsAlias([FromQuery] int? days = 7, [FromQuery(Name = "start_date")] string? startDate = null, [FromQuery(Name = "end_date")] string? endDate = null, CancellationToken cancellationToken = default) => GetCharts(days, startDate, endDate, cancellationToken);

    private async Task<IActionResult> GetCharts(int? days, string? startDate, string? endDate, CancellationToken cancellationToken)
    {
        var userId = AuthenticatedUserResolver.GetUserId(HttpContext);
        if (userId is null) return Unauthorized();
        if (!await AdminDashboardAuthorization.IsAdminAsync(HttpContext, userId.Value, adminService, cancellationToken))
            return StatusCode(403, ProblemDetails("forbidden", "Admin privileges required to access Admin Dashboard."));
        try { return Ok(await adminService.GetChartSeriesAsync(days, startDate, endDate, cancellationToken)); }
        catch (ArgumentOutOfRangeException ex) { return StatusCode(400, ProblemDetails("invalid_period_days", ex.Message)); }
        catch (ArgumentException ex) { return StatusCode(400, ProblemDetails("invalid_date_range", ex.Message)); }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        { logger.LogError(ex, "Database failure while querying admin chart series."); return StatusCode(503, ProblemDetails("charts_storage_unavailable", "Unable to retrieve chart data from database. Please try again later.")); }
    }

    private static ProblemDetails ProblemDetails(string title, string detail) => new() { Title = title, Detail = detail };
}
