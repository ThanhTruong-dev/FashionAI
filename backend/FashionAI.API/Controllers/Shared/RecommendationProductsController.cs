using FashionAI.Core.Common;
using FashionAI.Core.Contracts.Catalog;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Data.SqlClient;

namespace FashionAI.API.Controllers.Shared;

[ApiController]
[Route("api/v1/recommendation-products")]
public sealed class RecommendationProductsController(
    IRecommendationProductService service,
    ILogger<RecommendationProductsController> logger) : ControllerBase
{
    private const int MaxPageSize = RecommendationCatalogLimits.MaxPageSize;

    [HttpGet(Name = "GetRecommendationProducts")]
    public async Task<IActionResult> Get(
        [FromQuery] int page = 1,
        [FromQuery(Name = "page_size")] int pageSize = 50,
        [FromQuery] string source = "all",
        [FromQuery] string? marketplace = null,
        [FromQuery] string? search = null,
        [FromQuery(Name = "category_id")] int? categoryId = null,
        [FromQuery(Name = "style_id")] int? styleId = null,
        [FromQuery(Name = "min_price")] decimal? minPrice = null,
        [FromQuery(Name = "max_price")] decimal? maxPrice = null,
        CancellationToken cancellationToken = default)
    {
        var errors = new Dictionary<string, string[]>();
        if (page < 1) errors["page"] = ["page must be at least 1."];
        if (pageSize is < 1 or > MaxPageSize) errors["page_size"] = [$"page_size must be between 1 and {MaxPageSize}."];
        if (page > 0 && pageSize > 0 && (long)(page - 1) * pageSize > int.MaxValue)
            errors["page"] = ["The requested offset is too large."];

        var normalizedSource = source?.Trim().ToLowerInvariant() ?? "all";
        if (normalizedSource is not ("all" or "sql_server" or "external"))
            errors["source"] = ["source must be all, sql_server or external."];
        var normalizedMarketplace = marketplace?.Trim().ToLowerInvariant();
        if (normalizedMarketplace is not null && normalizedMarketplace is not ("shopee" or "lazada"))
            errors["marketplace"] = ["marketplace must be shopee or lazada."];
        if (normalizedSource == "sql_server" && normalizedMarketplace is not null)
            errors["marketplace"] = ["marketplace filter is only applicable when source is 'all' or 'external'."];

        if (categoryId is <= 0)
            errors["category_id"] = ["category_id must be at least 1."];
        if (styleId is <= 0)
            errors["style_id"] = ["style_id must be at least 1."];
        if (minPrice is < 0)
            errors["min_price"] = ["min_price must be at least 0."];
        if (maxPrice is < 0)
            errors["max_price"] = ["max_price must be at least 0."];
        if (minPrice.HasValue && maxPrice.HasValue && minPrice.Value > maxPrice.Value)
            errors["min_price"] = ["min_price cannot be greater than max_price."];

        if (errors.Count > 0)
        {
            var details = errors.SelectMany(pair => pair.Value.Select(error => $"{pair.Key}: {error}"));
            return BadRequest(ApiResponse<object?>.Failure("One or more query parameters are invalid.", details.ToArray()));
        }

        try
        {
            var result = await service.GetPageAsync(
                page,
                pageSize,
                normalizedSource,
                normalizedMarketplace,
                cancellationToken,
                search,
                categoryId,
                styleId,
                minPrice,
                maxPrice);
            return Ok(ApiResponse<object?>.Ok(result));
        }
        catch (Exception exception) when (exception is SqlException or TimeoutException)
        {
            logger.LogError(exception, "Could not read the recommendation catalog from SQL Server.");
            return StatusCode(StatusCodes.Status503ServiceUnavailable,
                ApiResponse<object?>.Failure("The product catalog could not be read. Please try again later."));
        }
    }
}
