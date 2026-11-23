using System.Security.Claims;
using FashionAI.Core.Abstractions;
using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Community;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers.User;

[ApiController]
[Route("api/v1/users/{userId:int}/follow")]
[Authorize]
public sealed class UsersController(IEngagementService engagementService) : ControllerBase
{
    [HttpPost]
    public async Task<IActionResult> Follow(int userId, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var followerId)) return Unauthorized(ApiResponse<FollowResponse>.Fail("Invalid user identity.", "The authenticated token has no valid UserId claim."));
        try
        {
            var response = await engagementService.FollowAsync(followerId, userId, cancellationToken);
            return Ok(ApiResponse<FollowResponse>.Ok(response, "User followed."));
        }
        catch (CommunityValidationException exception)
        {
            return BadRequest(ApiResponse<FollowResponse>.Fail("Invalid follow request.", exception.Message));
        }
        catch (UnauthorizedAccessException)
        {
            return Unauthorized(ApiResponse<FollowResponse>.Fail("Account unavailable.", "The authenticated account is not active."));
        }
        catch (KeyNotFoundException exception)
        {
            return NotFound(ApiResponse<FollowResponse>.Fail("User not found.", exception.Message));
        }
    }

    [HttpDelete]
    public async Task<IActionResult> Unfollow(int userId, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var followerId)) return Unauthorized(ApiResponse<FollowResponse>.Fail("Invalid user identity.", "The authenticated token has no valid UserId claim."));
        try
        {
            var response = await engagementService.UnfollowAsync(followerId, userId, cancellationToken);
            return Ok(ApiResponse<FollowResponse>.Ok(response, "User unfollowed."));
        }
        catch (CommunityValidationException exception)
        {
            return BadRequest(ApiResponse<FollowResponse>.Fail("Invalid follow request.", exception.Message));
        }
        catch (UnauthorizedAccessException)
        {
            return Unauthorized(ApiResponse<FollowResponse>.Fail("Account unavailable.", "The authenticated account is not active."));
        }
        catch (KeyNotFoundException exception)
        {
            return NotFound(ApiResponse<FollowResponse>.Fail("User not found.", exception.Message));
        }
    }

    [HttpGet("status")]
    public async Task<IActionResult> GetStatus(int userId, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var followerId)) return Unauthorized(ApiResponse<FollowResponse>.Fail("Invalid user identity.", "The authenticated token has no valid UserId claim."));
        try
        {
            var response = await engagementService.GetFollowStatusAsync(followerId, userId, cancellationToken);
            return response is null
                ? NotFound(ApiResponse<FollowResponse>.Fail("User not found.", "The target account does not exist or is inactive."))
                : Ok(ApiResponse<FollowResponse>.Ok(response, "Follow status retrieved."));
        }
        catch (UnauthorizedAccessException)
        {
            return Unauthorized(ApiResponse<FollowResponse>.Fail("Account unavailable.", "The authenticated account is not active."));
        }
    }

    [HttpGet("/api/v1/users/{userId:int}/followers")]
    [AllowAnonymous]
    public async Task<IActionResult> GetFollowers(int userId, CancellationToken cancellationToken)
    {
        var followers = await engagementService.GetFollowersAsync(userId, cancellationToken);
        return Ok(ApiResponse<IReadOnlyList<UserFollowDto>>.Ok(followers, "Followers retrieved."));
    }

    [HttpGet("/api/v1/users/{userId:int}/following")]
    [AllowAnonymous]
    public async Task<IActionResult> GetFollowing(int userId, CancellationToken cancellationToken)
    {
        var following = await engagementService.GetFollowingAsync(userId, cancellationToken);
        return Ok(ApiResponse<IReadOnlyList<UserFollowDto>>.Ok(following, "Following retrieved."));
    }

    [HttpGet("/api/v1/users/{userId:int}/public-profile")]
    [AllowAnonymous]
    public async Task<IActionResult> GetPublicProfile(int userId, CancellationToken cancellationToken)
    {
        var profile = await engagementService.GetPublicProfileAsync(userId, cancellationToken);
        return profile is null
            ? NotFound(ApiResponse<PublicUserProfileDto>.Fail("User not found.", "Người dùng không tồn tại hoặc tài khoản không hoạt động."))
            : Ok(ApiResponse<PublicUserProfileDto>.Ok(profile, "Public profile retrieved."));
    }

    [HttpGet("/api/v1/users/me/notifications")]
    [Authorize]
    public async Task<IActionResult> GetMyNotifications([FromQuery] int limit = 25, CancellationToken cancellationToken = default)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(ApiResponse<UserNotificationsResponse>.Fail("Invalid user identity.", "Phiên đăng nhập không hợp lệ."));

        var response = await engagementService.GetUserNotificationsAsync(userId, limit, cancellationToken);
        return Ok(ApiResponse<UserNotificationsResponse>.Ok(response, "Notifications retrieved."));
    }
}
