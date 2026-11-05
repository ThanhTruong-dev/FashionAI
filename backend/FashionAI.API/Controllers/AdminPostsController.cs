using System.ComponentModel.DataAnnotations;
using System.Security.Claims;
using FashionAI.Core.Abstractions;
using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Admin;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers;

[ApiController]
[Route("api/v1/admin/posts")]
[Authorize(Roles = "Admin")]
public sealed class AdminPostsController(IAdminPostService adminPostService) : ControllerBase
{
    [HttpGet]
    public async Task<IActionResult> GetPage([FromQuery] string? status, [FromQuery, Range(1, 1_000_000)] int page = 1,
        [FromQuery, Range(1, 100)] int pageSize = 20, CancellationToken cancellationToken = default)
    {
        if (!TryGetAdminId(out var adminId)) return Unauthorized(ApiResponse<PagedAdminPostsResponse>.Fail("Invalid admin identity.", "The authenticated token has no valid UserId claim."));
        try
        {
            var response = await adminPostService.GetPageAsync(adminId, status, page, pageSize, cancellationToken);
            return Ok(ApiResponse<PagedAdminPostsResponse>.Ok(response, "Posts retrieved for moderation."));
        }
        catch (UnauthorizedAccessException)
        {
            return StatusCode(StatusCodes.Status403Forbidden, ApiResponse<PagedAdminPostsResponse>.Fail("Forbidden.", "The authenticated account is not an active Admin."));
        }
        catch (ModerationValidationException exception)
        {
            return BadRequest(ApiResponse<PagedAdminPostsResponse>.Fail("Invalid filter.", exception.Message));
        }
    }

    [HttpGet("{postId:int}")]
    public async Task<IActionResult> GetById(int postId, CancellationToken cancellationToken)
    {
        if (!TryGetAdminId(out var adminId)) return Unauthorized(ApiResponse<AdminPostResponse>.Fail("Invalid admin identity.", "The authenticated token has no valid UserId claim."));
        try
        {
            var response = await adminPostService.GetByIdAsync(adminId, postId, cancellationToken);
            return response is null
                ? NotFound(ApiResponse<AdminPostResponse>.Fail("Post not found.", "The post does not exist."))
                : Ok(ApiResponse<AdminPostResponse>.Ok(response, "Post retrieved for moderation."));
        }
        catch (UnauthorizedAccessException)
        {
            return StatusCode(StatusCodes.Status403Forbidden, ApiResponse<AdminPostResponse>.Fail("Forbidden.", "The authenticated account is not an active Admin."));
        }
    }

    [HttpPatch("{postId:int}/hide")]
    public async Task<IActionResult> Hide(int postId, [FromBody] ModeratePostRequest request, CancellationToken cancellationToken)
    {
        if (!TryGetAdminId(out var adminId)) return Unauthorized(ApiResponse<ModerationResultResponse>.Fail("Invalid admin identity.", "The authenticated token has no valid UserId claim."));
        try
        {
            var response = await adminPostService.HideAsync(adminId, postId, request.Reason, cancellationToken);
            return response is null
                ? NotFound(ApiResponse<ModerationResultResponse>.Fail("Post not found.", "The post does not exist."))
                : Ok(ApiResponse<ModerationResultResponse>.Ok(response, "Post hidden."));
        }
        catch (UnauthorizedAccessException)
        {
            return StatusCode(StatusCodes.Status403Forbidden, ApiResponse<ModerationResultResponse>.Fail("Forbidden.", "The authenticated account is not an active Admin."));
        }
        catch (ModerationValidationException exception)
        {
            return BadRequest(ApiResponse<ModerationResultResponse>.Fail("Invalid moderation request.", exception.Message));
        }
        catch (ModerationStateConflictException exception)
        {
            return Conflict(ApiResponse<ModerationResultResponse>.Fail("Invalid post state.", exception.Message));
        }
    }

    [HttpPatch("{postId:int}/restore")]
    public async Task<IActionResult> Restore(int postId, CancellationToken cancellationToken)
    {
        if (!TryGetAdminId(out var adminId)) return Unauthorized(ApiResponse<ModerationResultResponse>.Fail("Invalid admin identity.", "The authenticated token has no valid UserId claim."));
        try
        {
            var response = await adminPostService.RestoreAsync(adminId, postId, cancellationToken);
            return response is null
                ? NotFound(ApiResponse<ModerationResultResponse>.Fail("Post not found.", "The post does not exist."))
                : Ok(ApiResponse<ModerationResultResponse>.Ok(response, "Post restored."));
        }
        catch (UnauthorizedAccessException)
        {
            return StatusCode(StatusCodes.Status403Forbidden, ApiResponse<ModerationResultResponse>.Fail("Forbidden.", "The authenticated account is not an active Admin."));
        }
        catch (ModerationStateConflictException exception)
        {
            return Conflict(ApiResponse<ModerationResultResponse>.Fail("Invalid post state.", exception.Message));
        }
    }

    [HttpDelete("{postId:int}")]
    public async Task<IActionResult> Delete(int postId, [FromBody] DeletePostRequest request, CancellationToken cancellationToken)
    {
        if (!TryGetAdminId(out var adminId)) return Unauthorized(ApiResponse<ModerationResultResponse>.Fail("Invalid admin identity.", "The authenticated token has no valid UserId claim."));
        try
        {
            var response = await adminPostService.DeleteAsync(adminId, postId, request.Reason, cancellationToken);
            return response is null
                ? NotFound(ApiResponse<ModerationResultResponse>.Fail("Post not found.", "The post does not exist."))
                : Ok(ApiResponse<ModerationResultResponse>.Ok(response, "Post deleted."));
        }
        catch (UnauthorizedAccessException)
        {
            return StatusCode(StatusCodes.Status403Forbidden, ApiResponse<ModerationResultResponse>.Fail("Forbidden.", "The authenticated account is not an active Admin."));
        }
        catch (ModerationValidationException exception)
        {
            return BadRequest(ApiResponse<ModerationResultResponse>.Fail("Invalid moderation request.", exception.Message));
        }
        catch (ModerationStateConflictException exception)
        {
            return Conflict(ApiResponse<ModerationResultResponse>.Fail("Invalid post state.", exception.Message));
        }
    }

    private bool TryGetAdminId(out int adminId)
    {
        var claim = User.FindFirstValue("user_id") ?? User.FindFirstValue("UserId") ?? User.FindFirstValue(ClaimTypes.NameIdentifier);
        return int.TryParse(claim, out adminId) && adminId > 0;
    }
}
