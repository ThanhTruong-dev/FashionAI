using FashionAI.API.Authorization;
using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Merchant;
using FashionAI.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers.Shared;

[ApiController, Authorize(Roles = "Merchant,Admin")]
[Route("api/v1/merchant-support")]
public sealed class MerchantSupportController(IMerchantSupportService service) : ControllerBase
{
    private bool IsAdmin => User.IsInRole("Admin");

    [HttpGet]
    public Task<IActionResult> List([FromQuery] int page = 1, CancellationToken ct = default) => RunForUser(async userId => Ok(ApiResponse<MerchantSupportPage>.Ok(await service.ListAsync(userId, IsAdmin, page, ct), "Đã tải phản hồi.")));
    [HttpGet("notifications")]
    public Task<IActionResult> Notifications(CancellationToken ct) => RunForUser(async userId => Ok(ApiResponse<MerchantSupportNotifications>.Ok(await service.NotificationsAsync(userId, IsAdmin, ct), "Đã tải thông báo.")));
    [HttpGet("{id:int:min(1)}")]
    public Task<IActionResult> Get(int id, [FromQuery] int? beforeMessageId, CancellationToken ct) => RunForUser(async userId => Ok(ApiResponse<MerchantSupportDetail>.Ok(await service.GetAsync(userId, IsAdmin, id, beforeMessageId, ct), "Đã tải trao đổi.")));
    [HttpPost, Authorize(Roles = "Merchant")]
    public Task<IActionResult> Create(CreateMerchantSupportRequest request, CancellationToken ct) => RunForUser(async userId =>
    {
        var id = await service.CreateAsync(userId, request, ct);
        return CreatedAtAction(nameof(Get), new { id }, ApiResponse<object>.Ok(new { id }, "Đã gửi phản hồi đến Admin."));
    });
    [HttpPost("{id:int:min(1)}/messages")]
    public Task<IActionResult> Reply(int id, ReplyMerchantSupportRequest request, CancellationToken ct) => RunForUser(async userId =>
    {
        await service.ReplyAsync(userId, IsAdmin, id, request, ct);
        return Ok(ApiResponse<object>.Ok(new { sent = true }, "Đã gửi trả lời."));
    });
    [HttpPost("{id:int:min(1)}/read")]
    public Task<IActionResult> Read(int id, ReadMerchantSupportRequest request, CancellationToken ct) => RunForUser(async userId =>
    {
        await service.MarkReadAsync(userId, IsAdmin, id, request.LastReadMessageId, ct);
        return Ok(ApiResponse<object>.Ok(new { read = true }, "Đã đánh dấu đã đọc."));
    });
    [HttpPatch("{id:int:min(1)}/status"), Authorize(Roles = "Admin")]
    public Task<IActionResult> Status(int id, MerchantSupportStatusRequest request, CancellationToken ct) => RunForUser(async userId =>
    {
        await service.SetStatusAsync(userId, id, request.Status, ct);
        return Ok(ApiResponse<object>.Ok(new { status = request.Status }, "Đã cập nhật trạng thái."));
    });
    private async Task<IActionResult> RunForUser(Func<Guid, Task<IActionResult>> action)
    {
        if (!AuthenticatedUserResolver.TryGetPublicId(User, out var userId))
            return Unauthorized(ApiResponse<object>.Fail("Phiên đăng nhập không hợp lệ."));
        try { return await action(userId); }
        catch (MerchantSupportException error) { return StatusCode(error.StatusCode, ApiResponse<object>.Fail(error.Message)); }
    }
}
