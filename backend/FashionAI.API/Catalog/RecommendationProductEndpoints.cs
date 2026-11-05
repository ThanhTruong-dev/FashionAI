using FashionAI.Core.Common;
using Microsoft.AspNetCore.Http.HttpResults;
using Microsoft.Data.SqlClient;
using FashionAI.API.Common;

namespace FashionAI.API.Catalog;

public static class RecommendationProductEndpoints
{
    public const int MaxPageSize = RecommendationCatalogLimits.MaxPageSize;

    public static IEndpointRouteBuilder MapRecommendationProducts(this IEndpointRouteBuilder endpoints)
    {
        endpoints.MapGet("/api/v1/recommendation-products", GetAsync)
            .AddEndpointFilter<ApiResponseEndpointFilter>()
            .WithName("GetRecommendationProducts")
            .WithSummary("Read active, available SQL Server and external catalog products in the AI v1 contract.")
            .WithDescription("page defaults to 1; page_size defaults to 50 (maximum 2000). " +
                "source: all, sql_server or external. marketplace: shopee or lazada (optional filter for external products).");
        return endpoints;
    }

    private static async Task<IResult> GetAsync(
        RecommendationProductService service, ILogger<RecommendationProductService> logger,
        CancellationToken cancellationToken, int page = 1, int page_size = 50, string source = "all", string? marketplace = null)
    {
        var errors = new Dictionary<string, string[]>();
        if (page < 1)
            errors["page"] = ["page must be at least 1."];
        if (page_size is < 1 or > MaxPageSize)
            errors["page_size"] = [$"page_size must be between 1 and {MaxPageSize}."];
        if (page > 0 && page_size > 0 && (long)(page - 1) * page_size > int.MaxValue)
            errors["page"] = ["The requested offset is too large."];

        var normalizedSource = source?.Trim().ToLowerInvariant() ?? "all";
        if (normalizedSource is not ("all" or "sql_server" or "external"))
            errors["source"] = ["source must be all, sql_server or external."];

        var normalizedMarketplace = marketplace?.Trim().ToLowerInvariant();
        if (normalizedMarketplace is not null && normalizedMarketplace is not ("shopee" or "lazada"))
            errors["marketplace"] = ["marketplace must be shopee or lazada."];

        if (normalizedSource == "sql_server" && normalizedMarketplace is not null)
            errors["marketplace"] = ["marketplace filter is only applicable when source is 'all' or 'external'."];

        if (errors.Count > 0)
        {
            var details = errors.SelectMany(pair => pair.Value.Select(error => $"{pair.Key}: {error}"));
            return Results.Json(
                ApiResponse<object?>.Failure("One or more query parameters are invalid.", details.ToArray()),
                statusCode: StatusCodes.Status400BadRequest);
        }

        try
        {
            return TypedResults.Ok(await service.GetPageAsync(page, page_size, normalizedSource, normalizedMarketplace, cancellationToken));
        }
        catch (Exception exception) when (exception is SqlException or TimeoutException)
        {
            logger.LogError(exception, "Could not read the recommendation catalog from SQL Server.");
            return Results.Json(
                ApiResponse<object?>.Failure("The product catalog could not be read. Please try again later."),
                statusCode: StatusCodes.Status503ServiceUnavailable);
        }
    }
}
