using FashionAI.API.Authorization;
using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Merchant;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers.Merchant;

[ApiController]
[Authorize(Roles = "Merchant")]
[Route("api/v1/merchants/products")]
public sealed class MerchantProductsController(IMerchantProductService productService) : ControllerBase
{
    [HttpGet]
    [ProducesResponseType(typeof(ApiResponse<PagedMerchantProductsResponse>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<PagedMerchantProductsResponse>), StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(typeof(ApiResponse<PagedMerchantProductsResponse>), StatusCodes.Status403Forbidden)]
    public async Task<IActionResult> GetProducts(
        [FromQuery] int page = 1,
        [FromQuery(Name = "page_size")] int pageSize = 10,
        [FromQuery] string? search = null,
        [FromQuery] string? status = null,
        [FromQuery] string? style = null,
        CancellationToken cancellationToken = default)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(ApiResponse<PagedMerchantProductsResponse>.Fail("Invalid user identity."));

        try
        {
            var result = await productService.GetProductsAsync(userId, page, pageSize, search, status, style, cancellationToken);
            return Ok(ApiResponse<PagedMerchantProductsResponse>.Ok(result, "Products retrieved."));
        }
        catch (UnauthorizedAccessException ex)
        {
            return StatusCode(StatusCodes.Status403Forbidden, ApiResponse<PagedMerchantProductsResponse>.Fail(ex.Message));
        }
    }

    [HttpGet("{productId:int}")]
    [ProducesResponseType(typeof(ApiResponse<MerchantProductDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<MerchantProductDto>), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> GetById(int productId, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(ApiResponse<MerchantProductDto>.Fail("Invalid user identity."));

        try
        {
            var product = await productService.GetProductByIdAsync(userId, productId, cancellationToken);
            if (product is null)
                return NotFound(ApiResponse<MerchantProductDto>.Fail("Sản phẩm không tồn tại hoặc không thuộc sở hữu của bạn."));

            return Ok(ApiResponse<MerchantProductDto>.Ok(product, "Product details retrieved."));
        }
        catch (UnauthorizedAccessException ex)
        {
            return StatusCode(StatusCodes.Status403Forbidden, ApiResponse<MerchantProductDto>.Fail(ex.Message));
        }
    }

    [HttpPost]
    [ProducesResponseType(typeof(ApiResponse<MerchantProductDto>), StatusCodes.Status201Created)]
    [ProducesResponseType(typeof(ApiResponse<MerchantProductDto>), StatusCodes.Status400BadRequest)]
    public async Task<IActionResult> Create([FromBody] CreateMerchantProductRequest request, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(ApiResponse<MerchantProductDto>.Fail("Invalid user identity."));

        try
        {
            var product = await productService.CreateProductAsync(userId, request, cancellationToken);
            return StatusCode(StatusCodes.Status201Created, ApiResponse<MerchantProductDto>.Ok(product, "Product created."));
        }
        catch (ArgumentException ex)
        {
            return BadRequest(ApiResponse<MerchantProductDto>.Fail(ex.Message));
        }
        catch (UnauthorizedAccessException ex)
        {
            return StatusCode(StatusCodes.Status403Forbidden, ApiResponse<MerchantProductDto>.Fail(ex.Message));
        }
    }

    [HttpPut("{productId:int}")]
    [ProducesResponseType(typeof(ApiResponse<MerchantProductDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<MerchantProductDto>), StatusCodes.Status400BadRequest)]
    [ProducesResponseType(typeof(ApiResponse<MerchantProductDto>), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> Update(int productId, [FromBody] UpdateMerchantProductRequest request, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(ApiResponse<MerchantProductDto>.Fail("Invalid user identity."));

        try
        {
            var product = await productService.UpdateProductAsync(userId, productId, request, cancellationToken);
            if (product is null)
                return NotFound(ApiResponse<MerchantProductDto>.Fail("Sản phẩm không tồn tại hoặc không thuộc sở hữu của bạn."));

            return Ok(ApiResponse<MerchantProductDto>.Ok(product, "Product updated."));
        }
        catch (ArgumentException ex)
        {
            return BadRequest(ApiResponse<MerchantProductDto>.Fail(ex.Message));
        }
        catch (UnauthorizedAccessException ex)
        {
            return StatusCode(StatusCodes.Status403Forbidden, ApiResponse<MerchantProductDto>.Fail(ex.Message));
        }
    }

    [HttpDelete("{productId:int}")]
    [ProducesResponseType(typeof(ApiResponse<object?>), StatusCodes.Status200OK)]
    [ProducesResponseType(typeof(ApiResponse<object?>), StatusCodes.Status404NotFound)]
    public async Task<IActionResult> Delete(int productId, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(ApiResponse<object?>.Fail("Invalid user identity."));

        try
        {
            var success = await productService.DeleteProductAsync(userId, productId, cancellationToken);
            if (!success)
                return NotFound(ApiResponse<object?>.Fail("Sản phẩm không tồn tại hoặc không thuộc sở hữu của bạn."));

            return Ok(ApiResponse<object?>.Ok(null, "Product deleted."));
        }
        catch (UnauthorizedAccessException ex)
        {
            return StatusCode(StatusCodes.Status403Forbidden, ApiResponse<object?>.Fail(ex.Message));
        }
    }
}

