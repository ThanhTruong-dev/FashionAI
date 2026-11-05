using System.Security.Claims;
using Microsoft.AspNetCore.Http.HttpResults;
using Microsoft.Data.SqlClient;
using FashionAI.API.Common;

namespace FashionAI.API.History;

public static class AiHistoryEndpoints
{
    public static IEndpointRouteBuilder MapAiHistory(this IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup("/api/v1/recommendations/history");
        group.AddEndpointFilter<ApiResponseEndpointFilter>();

        group.MapGet("/", GetHistoryAsync)
            .WithName("GetUserRecommendationHistory")
            .WithSummary("Get authenticated user's AI analysis and recommendation history.")
            .WithDescription("Requires user authentication. Users can only view their own history.");

        group.MapGet("/{id:int}", GetHistoryDetailAsync)
            .WithName("GetRecommendationHistoryDetail")
            .WithSummary("Get detail of an AI analysis and recommendation run.")
            .WithDescription("Requires user authentication. Users can only view their own history detail.");

        return endpoints;
    }

    private static async Task<IResult> GetHistoryAsync(
        HttpContext httpContext,
        IAiHistoryService historyService,
        ILogger<AiHistoryService> logger,
        CancellationToken cancellationToken,
        int page = 1,
        int page_size = 20)
    {
        var userId = GetAuthenticatedUserId(httpContext);
        if (userId is null)
        {
            return TypedResults.Unauthorized();
        }

        if (page < 1) page = 1;
        if (page_size is < 1 or > 100) page_size = 20;

        try
        {
            var result = await historyService.GetUserHistoryAsync(userId.Value, page, page_size, cancellationToken);
            return TypedResults.Ok(result);
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        {
            logger.LogError(ex, "Failed to read AI recommendation history from database for user {UserId}.", userId);
            return TypedResults.Problem(
                statusCode: StatusCodes.Status503ServiceUnavailable,
                title: "history_unavailable",
                detail: "Unable to read recommendation history from database. Please try again later.");
        }
    }

    private static async Task<IResult> GetHistoryDetailAsync(
        int id,
        HttpContext httpContext,
        IAiHistoryService historyService,
        ILogger<AiHistoryService> logger,
        CancellationToken cancellationToken)
    {
        var userId = GetAuthenticatedUserId(httpContext);
        if (userId is null)
        {
            return TypedResults.Unauthorized();
        }

        try
        {
            var detail = await historyService.GetHistoryDetailAsync(userId.Value, id, cancellationToken);
            if (detail is null)
            {
                return TypedResults.NotFound(new { message = $"Recommendation history with ID {id} not found." });
            }

            return TypedResults.Ok(detail);
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        {
            logger.LogError(ex, "Failed to read AI recommendation history detail from database for user {UserId}, request {RequestId}.", userId, id);
            return TypedResults.Problem(
                statusCode: StatusCodes.Status503ServiceUnavailable,
                title: "history_unavailable",
                detail: "Unable to read recommendation history detail from database. Please try again later.");
        }
    }

    public static int? GetAuthenticatedUserId(HttpContext context)
    {
        // 1. Standard claims-based identity
        var claimValues = new[]
        {
            context.User.FindFirst("user_id")?.Value,
            context.User.FindFirst(ClaimTypes.NameIdentifier)?.Value,
            context.User.FindFirst("sub")?.Value
        };
        foreach (var claimValue in claimValues)
        {
            if (int.TryParse(claimValue, out var claimUserId) && claimUserId > 0)
                return claimUserId;
        }

        // 2. In Development mode, support X-User-Id header for testing
        var env = context.RequestServices?.GetService<IWebHostEnvironment>();
        if (env != null && env.IsDevelopment())
        {
            if (context.Request.Headers.TryGetValue("X-User-Id", out var headerValue) &&
                int.TryParse(headerValue, out var headerUserId) && headerUserId > 0)
            {
                return headerUserId;
            }
        }

        return null;
    }
}
