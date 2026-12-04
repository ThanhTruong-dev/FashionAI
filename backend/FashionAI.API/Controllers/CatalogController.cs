using System.ComponentModel.DataAnnotations;
using FashionAI.API.Authorization;
using FashionAI.Core.Catalog;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers;

[ApiController]
[Route("api/v1/catalog")]
public class CatalogController(ICatalogExperienceService service) : ControllerBase
{
    private OkObjectResult Success<T>(T data, string message = "Thành công.") => Ok(new ApiResponse<T>(true, message, data));

    [HttpGet("products")]
    public async Task<IActionResult> Discover([FromQuery, StringLength(200)] string? query,
        [FromQuery, StringLength(50)] string? tag, CancellationToken ct) => Success(await service.DiscoverAsync(query, tag, ct));

    [HttpGet("suggestions")]
    public async Task<IActionResult> Suggest([FromQuery, StringLength(200)] string? query,
        [FromQuery, RegularExpression("^#[a-fA-F0-9]{6}$")] string? color,
        [FromQuery, Range(1, int.MaxValue)] int? productId, CancellationToken ct) =>
        Success(await service.SuggestAsync(query, color, productId, ct));

    private int? SettingsOwnerId => User.IsInRole("Merchant")
        ? AuthenticatedUserResolver.GetUserId(User) ?? throw new CatalogException(403, "Không xác định được chủ cửa hàng.")
        : null;

    [HttpGet("settings")]
    public async Task<IActionResult> Settings(CancellationToken ct) => Success(await service.SettingsAsync(SettingsOwnerId, ct));

    [HttpPut("settings"), Authorize(Roles = "Merchant,Admin")]
    public async Task<IActionResult> SaveSettings(StoreSettingsRequest request, CancellationToken ct) => Success(await service.SaveSettingsAsync(SettingsOwnerId, request, ct));

    [HttpGet("looks")]
    public async Task<IActionResult> Looks(CancellationToken ct) => Success(await service.LooksAsync(ct));

    [HttpGet("shops/{ownerUserId:int:min(1)}")]
    public async Task<IActionResult> Shop(int ownerUserId, [FromQuery, Range(1, 1_000_000)] int page = 1, CancellationToken ct = default) =>
        Success(await service.ShopAsync(ownerUserId, page, false, ct));

    [HttpGet("shops/mine"), Authorize(Roles = "Merchant")]
    public async Task<IActionResult> OwnShop([FromQuery, Range(1, 1_000_000)] int page = 1, CancellationToken ct = default) =>
        Success(await service.ShopAsync(AuthenticatedUserResolver.GetUserId(User)
            ?? throw new CatalogException(403, "Không xác định được chủ cửa hàng."), page, true, ct));

    [HttpPost("looks"), Authorize(Roles = "Merchant,Admin")]
    public async Task<IActionResult> CreateLook(SaveLookRequest request, CancellationToken ct)
    {
        if (!AuthenticatedUserResolver.TryGetPublicId(User, out var userId))
            return Unauthorized(new ApiResponse<object?>(false, "Phiên đăng nhập không hợp lệ.", null));

        var look = await service.SaveLookAsync(null, userId.ToString(), User.IsInRole("Admin"), request, ct);
        return StatusCode(201, new ApiResponse<LookResponse>(true, "Đã đăng ảnh phối đồ.", look));
    }

    [HttpPut("looks/{id:int:min(1)}"), Authorize(Roles = "Merchant,Admin")]
    public async Task<IActionResult> UpdateLook(int id, SaveLookRequest request, CancellationToken ct)
    {
        if (!AuthenticatedUserResolver.TryGetPublicId(User, out var userId))
            return Unauthorized(new ApiResponse<object?>(false, "Phiên đăng nhập không hợp lệ.", null));

        return Success(await service.SaveLookAsync(id, userId.ToString(), User.IsInRole("Admin"), request, ct));
    }

    [HttpDelete("looks/{id:int:min(1)}"), Authorize(Roles = "Merchant,Admin")]
    public async Task<IActionResult> DeleteLook(int id, CancellationToken ct)
    {
        if (!AuthenticatedUserResolver.TryGetPublicId(User, out var userId))
            return Unauthorized(new ApiResponse<object?>(false, "Phiên đăng nhập không hợp lệ.", null));

        await service.DeleteLookAsync(id, userId.ToString(), User.IsInRole("Admin"), ct);
        return Success<object?>(null, "Đã xóa ảnh phối đồ.");
    }
}
