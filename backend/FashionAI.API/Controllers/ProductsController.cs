using FashionAI.Core.Catalog;
using FashionAI.API.Authorization;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers;

[ApiController]
[Authorize(Roles = "Merchant")]
[Route("api/v1/products")]
public class ProductsController(ICatalogProductService service) : ControllerBase
{
    [HttpPatch("{id:int:min(1)}/stock")]
    public async Task<IActionResult> Stock(int id, StockUpdateRequest request, CancellationToken ct)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(new ApiResponse<CatalogProductResponse>(false, "Không xác định được tài khoản.", null, ["Invalid user identity."]));
        return Ok(new ApiResponse<CatalogProductResponse>(true, "Đã cập nhật tồn kho.", await service.UpdateStockAsync(id, userId, request, ct)));
    }
    [HttpGet("mine")]
    public async Task<IActionResult> ListMine(CancellationToken ct)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(new ApiResponse<IReadOnlyList<CatalogProductResponse>>(false, "Không xác định được tài khoản.", null, ["Invalid user identity."]));
        return Ok(new ApiResponse<IReadOnlyList<CatalogProductResponse>>(true, "Danh sách sản phẩm của cửa hàng.", await service.ListByMerchantAsync(userId, ct)));
    }

    [HttpGet]
    [AllowAnonymous]
    public async Task<IActionResult> List(CancellationToken ct) =>
        Ok(new ApiResponse<IReadOnlyList<CatalogProductResponse>>(true, "Danh sách sản phẩm.", await service.ListAsync(ct)));

    [HttpGet("{id:int:min(1)}")]
    [AllowAnonymous]
    public async Task<IActionResult> Get(int id, CancellationToken ct) =>
        Ok(new ApiResponse<CatalogProductResponse>(
            true,
            "Thông tin sản phẩm.",
            await service.GetAsync(id, ct, AuthenticatedUserResolver.TryGetUserId(User, out var userId) ? userId : null)));

    [HttpPost]
    public async Task<IActionResult> Create(SaveCatalogProductRequest request, CancellationToken ct)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(new ApiResponse<CatalogProductResponse>(false, "Không xác định được tài khoản.", null, ["Invalid user identity."]));
        var product = await service.SaveAsync(null, userId, request, ct);
        return CreatedAtAction(nameof(Get), new { id = product.Id }, new ApiResponse<CatalogProductResponse>(true, "Đã thêm sản phẩm.", product));
    }

    [HttpPut("{id:int:min(1)}")]
    public async Task<IActionResult> Update(int id, SaveCatalogProductRequest request, CancellationToken ct)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(new ApiResponse<CatalogProductResponse>(false, "Không xác định được tài khoản.", null, ["Invalid user identity."]));
        return Ok(new ApiResponse<CatalogProductResponse>(true, "Đã lưu sản phẩm.", await service.SaveAsync(id, userId, request, ct)));
    }

    [HttpDelete("{id:int:min(1)}")]
    public async Task<IActionResult> Delete(int id, CancellationToken ct)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(new ApiResponse<object>(false, "Không xác định được tài khoản.", null, ["Invalid user identity."]));
        await service.DeleteAsync(id, userId, ct);
        return Ok(new ApiResponse<object>(true, "Đã ngừng bán sản phẩm.", null));
    }
}
