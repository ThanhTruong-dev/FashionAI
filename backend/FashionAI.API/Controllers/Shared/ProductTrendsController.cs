using System.ComponentModel.DataAnnotations;
using FashionAI.API.Authorization;
using FashionAI.Core.Contracts.ProductTrends;
using FashionAI.Core.DTOs;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers.Shared;

[ApiController]
[Authorize]
[Route("api/v1/ai/trends")]
public sealed class ProductTrendsController(IProductTrendService trends) : ControllerBase
{
    [HttpPost("analyze/{productId:int}")]
    [Authorize(Roles = "Merchant,Admin")]
    public async Task<IActionResult> Analyze(int productId, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId)) return Unauthorized(ApiResponse<ProductTrendAnalysisResult>.Fail("Invalid user identity."));
        try
        {
            var isAdmin = User.IsInRole("Admin");
            return Ok(ApiResponse<ProductTrendAnalysisResult>.Ok(await trends.AnalyzeProductAsync(productId, isAdmin ? null : userId, cancellationToken), "Product trend analysis completed."));
        }
        catch (KeyNotFoundException ex) { return NotFound(ApiResponse<ProductTrendAnalysisResult>.Fail(ex.Message)); }
        catch (UnauthorizedAccessException ex) { return StatusCode(403, ApiResponse<ProductTrendAnalysisResult>.Fail(ex.Message)); }
        catch (HttpRequestException) { return StatusCode(503, ApiResponse<ProductTrendAnalysisResult>.Fail("AI sentiment service is unavailable.")); }
    }

    [HttpPost("analyze-all")]
    [Authorize(Roles = "Admin")]
    public async Task<IActionResult> AnalyzeAll(CancellationToken cancellationToken)
    {
        try { return Ok(ApiResponse<ProductTrendBatchResponse>.Ok(await trends.AnalyzeAllProductsAsync(cancellationToken), "Product trend analysis completed.")); }
        catch (HttpRequestException) { return StatusCode(503, ApiResponse<ProductTrendBatchResponse>.Fail("AI sentiment service is unavailable.")); }
    }

    [HttpGet("summary")]
    [Authorize(Roles = "Admin")]
    public async Task<IActionResult> Summary(CancellationToken cancellationToken) =>
        Ok(ApiResponse<ProductTrendSummaryResponse>.Ok(await trends.GetSummaryAsync(cancellationToken), "Product trend summary retrieved."));

    [HttpGet("analyses")]
    [Authorize(Roles = "Admin")]
    public async Task<IActionResult> Analyses(
        [FromQuery, StringLength(150)] string? search,
        [FromQuery, Range(typeof(decimal), "0", "100")] decimal? minNegative,
        [FromQuery, Range(1, 1_000_000)] int page = 1,
        [FromQuery, Range(1, 100)] int pageSize = 20,
        CancellationToken cancellationToken = default) =>
        Ok(ApiResponse<ProductTrendPage>.Ok(await trends.SearchAnalysesAsync(search, minNegative, page, pageSize, cancellationToken),
            "Product trend analyses retrieved."));

    [HttpGet("products")]
    [Authorize(Roles = "Merchant")]
    public async Task<IActionResult> MerchantProducts(CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId)) return Unauthorized(ApiResponse<IReadOnlyList<ProductTrendAnalysisResult>>.Fail("Invalid user identity."));
        return Ok(ApiResponse<IReadOnlyList<ProductTrendAnalysisResult>>.Ok(await trends.GetMerchantProductsAsync(userId, cancellationToken), "Merchant product trend analyses retrieved."));
    }
}
