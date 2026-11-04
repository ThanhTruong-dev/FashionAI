using System.Security.Claims;
using FashionAI.API.History;
using Microsoft.Data.SqlClient;
using FashionAI.API.Common;

namespace FashionAI.API.Admin;

public static class AdminDashboardEndpoints
{
    public static IEndpointRouteBuilder MapAdminDashboard(this IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup("/api/v1/admin");
        group.AddEndpointFilter<ApiResponseEndpointFilter>();

        group.MapGet("/dashboard/overview", GetOverviewAsync)
            .WithName("GetAdminDashboardOverview")
            .WithSummary("Get real-time system overview statistics for Admin Dashboard.")
            .WithDescription("Requires authenticated Admin role. Returns real database metrics for users, merchants, products, community, moderation, AI runs, VIP subscriptions, credits, and campaigns.");

        group.MapGet("/overview", GetOverviewAsync)
            .WithName("GetAdminOverviewAlias")
            .WithSummary("Alias endpoint for Admin Dashboard overview.")
            .WithDescription("Requires authenticated Admin role.");

        group.MapGet("/dashboard/charts", GetChartsAsync)
            .WithName("GetAdminDashboardCharts")
            .WithSummary("Get daily time-series chart statistics (new users, posts, AI analyses, recommendation runs, campaigns).")
            .WithDescription("Requires Admin role. Supports days parameter (7 or 30, up to 90) or custom start_date and end_date. Days with no data return 0.");

        group.MapGet("/charts", GetChartsAsync)
            .WithName("GetAdminChartsAlias")
            .WithSummary("Alias endpoint for Admin Dashboard charts.")
            .WithDescription("Requires Admin role.");

        return endpoints;
    }

    private static async Task<IResult> GetOverviewAsync(
        HttpContext httpContext,
        IAdminDashboardService adminService,
        ILogger<AdminDashboardService> logger,
        CancellationToken cancellationToken)
    {
        // 1. Verify authentication
        var userId = AiHistoryEndpoints.GetAuthenticatedUserId(httpContext);
        if (userId is null)
        {
            return TypedResults.Unauthorized();
        }

        // 2. Verify Admin Role
        var isAdmin = await CheckIsAdminAsync(httpContext, userId.Value, adminService, cancellationToken);
        if (!isAdmin)
        {
            return TypedResults.Problem(
                statusCode: StatusCodes.Status403Forbidden,
                title: "forbidden",
                detail: "Admin privileges required to access Admin Dashboard.");
        }

        // 3. Compile and return real-time metrics
        try
        {
            var result = await adminService.GetOverviewMetricsAsync(cancellationToken);
            return TypedResults.Ok(result);
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        {
            logger.LogError(ex, "Database failure while compiling Admin Dashboard overview metrics.");
            return TypedResults.Problem(
                statusCode: StatusCodes.Status503ServiceUnavailable,
                title: "dashboard_storage_unavailable",
                detail: "Unable to load admin metrics from database. Please try again later.");
        }
    }

    private static async Task<IResult> GetChartsAsync(
        HttpContext httpContext,
        IAdminDashboardService adminService,
        ILogger<AdminDashboardService> logger,
        CancellationToken cancellationToken,
        int? days = 7,
        string? start_date = null,
        string? end_date = null)
    {
        // 1. Verify authentication
        var userId = AiHistoryEndpoints.GetAuthenticatedUserId(httpContext);
        if (userId is null)
        {
            return TypedResults.Unauthorized();
        }

        // 2. Verify Admin Role
        var isAdmin = await CheckIsAdminAsync(httpContext, userId.Value, adminService, cancellationToken);
        if (!isAdmin)
        {
            return TypedResults.Problem(
                statusCode: StatusCodes.Status403Forbidden,
                title: "forbidden",
                detail: "Admin privileges required to access Admin Dashboard.");
        }

        // 3. Compile and return chart series
        try
        {
            var result = await adminService.GetChartSeriesAsync(days, start_date, end_date, cancellationToken);
            return TypedResults.Ok(result);
        }
        catch (ArgumentOutOfRangeException ex)
        {
            return TypedResults.Problem(
                statusCode: StatusCodes.Status400BadRequest,
                title: "invalid_period_days",
                detail: ex.Message);
        }
        catch (ArgumentException ex)
        {
            return TypedResults.Problem(
                statusCode: StatusCodes.Status400BadRequest,
                title: "invalid_date_range",
                detail: ex.Message);
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        {
            logger.LogError(ex, "Database failure while querying admin chart series.");
            return TypedResults.Problem(
                statusCode: StatusCodes.Status503ServiceUnavailable,
                title: "charts_storage_unavailable",
                detail: "Unable to retrieve admin chart data from database. Please try again later.");
        }
    }

    public static async Task<bool> CheckIsAdminAsync(
        HttpContext context,
        int userId,
        IAdminDashboardService adminService,
        CancellationToken cancellationToken)
    {
        // 1. Claims-based check
        if (context.User.IsInRole("admin") ||
            context.User.IsInRole("Admin") ||
            context.User.HasClaim(ClaimTypes.Role, "admin") ||
            context.User.HasClaim(ClaimTypes.Role, "Admin") ||
            context.User.HasClaim("role", "admin"))
        {
            return true;
        }

        // 2. Development mode header check
        var env = context.RequestServices?.GetService<IWebHostEnvironment>();
        if (env != null && env.IsDevelopment())
        {
            if (context.Request.Headers.TryGetValue("X-User-Role", out var roleHeader) &&
                string.Equals(roleHeader.ToString().Trim(), "admin", StringComparison.OrdinalIgnoreCase))
            {
                return true;
            }
        }

        // 3. Database user_roles check
        return await adminService.IsAdminUserAsync(userId, cancellationToken);
    }
}

