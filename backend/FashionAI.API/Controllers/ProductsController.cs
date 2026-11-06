using FashionAI.Core.Catalog;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers;

[ApiController]
[Authorize(Roles = "Merchant,Admin")]
[Route("api/v1/products")]
public class ProductsController(ICatalogProductService service, ICatalogExperienceService experience) : ControllerBase
{
    [HttpPatch("{id:int:min(1)}/stock")]
    public async Task<IActionResult> Stock(int id, StockUpdateRequest request, CancellationToken ct) =>
        Ok(new ApiResponse<CatalogProductResponse>(true, "Đã cập nhật tồn kho.", await experience.UpdateStockAsync(id, request, ct)));
    [HttpGet]
    [AllowAnonymous]
    public async Task<IActionResult> List(CancellationToken ct) =>
        Ok(new ApiResponse<IReadOnlyList<CatalogProductResponse>>(true, "Danh sách sản phẩm.", await service.ListAsync(ct)));

    [HttpGet("{id:int:min(1)}")]
    [AllowAnonymous]
    public async Task<IActionResult> Get(int id, CancellationToken ct) =>
        Ok(new ApiResponse<CatalogProductResponse>(true, "Thông tin sản phẩm.", await service.GetAsync(id, ct)));

    [HttpPost]
    public async Task<IActionResult> Create(SaveCatalogProductRequest request, CancellationToken ct)
    {
        var product = await service.SaveAsync(null, request, ct);
        return CreatedAtAction(nameof(Get), new { id = product.Id }, new ApiResponse<CatalogProductResponse>(true, "Đã thêm sản phẩm.", product));
    }

    [HttpPut("{id:int:min(1)}")]
    public async Task<IActionResult> Update(int id, SaveCatalogProductRequest request, CancellationToken ct) =>
        Ok(new ApiResponse<CatalogProductResponse>(true, "Đã lưu sản phẩm.", await service.SaveAsync(id, request, ct)));

    [HttpDelete("{id:int:min(1)}")]
    public async Task<IActionResult> Delete(int id, CancellationToken ct)
    {
        await service.DeleteAsync(id, ct);
        return Ok(new ApiResponse<object>(true, "Đã xóa sản phẩm.", null));
    }
}
