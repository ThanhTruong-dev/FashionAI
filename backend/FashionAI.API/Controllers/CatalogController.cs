using System.ComponentModel.DataAnnotations;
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

    [HttpGet("settings")]
    public async Task<IActionResult> Settings(CancellationToken ct) => Success(await service.SettingsAsync(ct));

    [HttpPut("settings"), Authorize(Roles = "Merchant,Admin")]
    public async Task<IActionResult> SaveSettings(StoreSettingsRequest request, CancellationToken ct) => Success(await service.SaveSettingsAsync(request, ct));

    [HttpGet("looks")]
    public async Task<IActionResult> Looks(CancellationToken ct) => Success(await service.LooksAsync(ct));

    [HttpPost("looks"), Authorize(Roles = "Merchant,Admin")]
    public async Task<IActionResult> CreateLook(SaveLookRequest request, CancellationToken ct)
    {
        var look = await service.SaveLookAsync(null, User.FindFirst("UserId")!.Value, request, ct);
        return StatusCode(201, new ApiResponse<LookResponse>(true, "Đã đăng ảnh phối đồ.", look));
    }
    [HttpPut("looks/{id:int:min(1)}"), Authorize(Roles = "Merchant,Admin")]
    public async Task<IActionResult> UpdateLook(int id, SaveLookRequest request, CancellationToken ct) =>
        Success(await service.SaveLookAsync(id, User.FindFirst("UserId")!.Value, request, ct));

    [HttpDelete("looks/{id:int:min(1)}"), Authorize(Roles = "Merchant,Admin")]
    public async Task<IActionResult> DeleteLook(int id, CancellationToken ct)
    {
        await service.DeleteLookAsync(id, User.FindFirst("UserId")!.Value, ct);
        return Success<object?>(null, "Đã xóa ảnh phối đồ.");
    }
}
