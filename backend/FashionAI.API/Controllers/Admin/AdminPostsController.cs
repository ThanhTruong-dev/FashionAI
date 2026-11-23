using System.ComponentModel.DataAnnotations;
using System.Security.Claims;
using FashionAI.Core.Abstractions;
using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Admin;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers.Admin;

[ApiController]
[Route("api/v1/admin/posts")]
[Route("api/v1/admin/moderation/posts")]
[Authorize(Roles = "Admin")]
public sealed class AdminPostsController(IAdminPostService adminPostService) : ControllerBase
{
    [HttpGet]
    public async Task<IActionResult> GetPage([FromQuery] string? status, [FromQuery, Range(1, 1_000_000)] int page = 1,
        [FromQuery, Range(1, 100)] int pageSize = 20, CancellationToken cancellationToken = default)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var adminId)) return Unauthorized(ApiResponse<PagedAdminPostsResponse>.Fail("Invalid admin identity.", "The authenticated token has no valid UserId claim."));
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
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var adminId)) return Unauthorized(ApiResponse<AdminPostResponse>.Fail("Invalid admin identity.", "The authenticated token has no valid UserId claim."));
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
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var adminId)) return Unauthorized(ApiResponse<ModerationResultResponse>.Fail("Invalid admin identity.", "The authenticated token has no valid UserId claim."));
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
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var adminId)) return Unauthorized(ApiResponse<ModerationResultResponse>.Fail("Invalid admin identity.", "The authenticated token has no valid UserId claim."));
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
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var adminId)) return Unauthorized(ApiResponse<ModerationResultResponse>.Fail("Invalid admin identity.", "The authenticated token has no valid UserId claim."));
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

    [HttpPost("{postId:int}/approve")]
    public Task<IActionResult> Approve(int postId, [FromBody] AdminPostModerationRequest request, CancellationToken cancellationToken) =>
        Review(postId, request, true, cancellationToken);

    [HttpPost("{postId:int}/reject")]
    public Task<IActionResult> Reject(int postId, [FromBody] AdminPostModerationRequest request, CancellationToken cancellationToken) =>
        Review(postId, request, false, cancellationToken);

    private async Task<IActionResult> Review(int postId, AdminPostModerationRequest request, bool approve, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var adminId)) return Unauthorized(ApiResponse<ModerationResultResponse>.Fail("Invalid admin identity."));
        try
        {
            var response = await adminPostService.ReviewAsync(adminId, postId, approve, request.Reason, cancellationToken);
            return response is null
                ? NotFound(ApiResponse<ModerationResultResponse>.Fail("Post not found."))
                : Ok(ApiResponse<ModerationResultResponse>.Ok(response, response.Message));
        }
        catch (UnauthorizedAccessException)
        {
            return StatusCode(StatusCodes.Status403Forbidden, ApiResponse<ModerationResultResponse>.Fail("Forbidden."));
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

}
