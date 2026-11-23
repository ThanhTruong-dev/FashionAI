using System.Security.Claims;
using System.ComponentModel.DataAnnotations;
using FashionAI.Core.Abstractions;
using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Community;
using FashionAI.Core.DTOs.Posts;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers.User;

[ApiController]
[Route("api/v1/posts")]
public sealed class PostsController(IPostService postService, IEngagementService engagementService) : ControllerBase
{
    [HttpPost]
    [Authorize(Roles = "Shopper,Merchant")]
    public async Task<IActionResult> Create([FromBody] CreatePostRequest request, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId)) return Unauthorized(ApiResponse<PostResponse>.Fail("Invalid user identity.", "The authenticated token has no valid UserId claim."));
        try
        {
            var post = await postService.CreateAsync(userId, request, cancellationToken);
            return StatusCode(StatusCodes.Status201Created, ApiResponse<PostResponse>.Ok(post, "Post created."));
        }
        catch (PostValidationException exception)
        {
            return BadRequest(ApiResponse<PostResponse>.Fail("Invalid post data.", exception.Message));
        }
    }

    [HttpGet]
    [AllowAnonymous]
    public async Task<IActionResult> GetPage([FromQuery, Range(1, 1_000_000)] int page = 1, [FromQuery, Range(1, 50)] int pageSize = 20, [FromQuery, Range(1, int.MaxValue)] int? authorId = null, CancellationToken cancellationToken = default)
    {
        int? currentUserId = AuthenticatedUserResolver.TryGetUserId(User, out var authenticatedUserId) ? authenticatedUserId : null;
        var result = await postService.GetPageAsync(page, pageSize, authorId, currentUserId, cancellationToken);
        return Ok(ApiResponse<PagedPostsResponse>.Ok(result, "Posts retrieved."));
    }

    [HttpGet("saved")]
    [HttpGet("/api/v1/users/me/saved-posts")]
    [Authorize]
    public async Task<IActionResult> GetSavedPosts([FromQuery, Range(1, 1_000_000)] int page = 1, [FromQuery, Range(1, 50)] int pageSize = 20, CancellationToken cancellationToken = default)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId)) return Unauthorized(ApiResponse<PagedPostsResponse>.Fail("Invalid user identity.", "The authenticated token has no valid UserId claim."));
        var result = await postService.GetSavedPostsAsync(userId, page, pageSize, cancellationToken);
        return Ok(ApiResponse<PagedPostsResponse>.Ok(result, "Saved posts retrieved."));
    }

    [HttpGet("saved/ids")]
    [Authorize]
    public async Task<IActionResult> GetSavedPostIds(CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId)) return Unauthorized(ApiResponse<IReadOnlyList<int>>.Fail("Invalid user identity.", "The authenticated token has no valid UserId claim."));
        var result = await engagementService.GetSavedPostIdsAsync(userId, cancellationToken);
        return Ok(ApiResponse<IReadOnlyList<int>>.Ok(result, "Saved post IDs retrieved."));
    }

    [HttpGet("{postId:int}")]
    [AllowAnonymous]
    public async Task<IActionResult> GetById(int postId, CancellationToken cancellationToken)
    {
        int? currentUserId = AuthenticatedUserResolver.TryGetUserId(User, out var authenticatedUserId) ? authenticatedUserId : null;
        var post = await postService.GetByIdAsync(postId, currentUserId, cancellationToken);
        return post is null
            ? NotFound(ApiResponse<PostResponse>.Fail("Post not found.", "The post does not exist or is not publicly available."))
            : Ok(ApiResponse<PostResponse>.Ok(post, "Post retrieved."));
    }

    [HttpPut("{postId:int}")]
    [Authorize(Roles = "Shopper,Merchant")]
    public async Task<IActionResult> Update(int postId, [FromBody] UpdatePostRequest request, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(ApiResponse<PostResponse>.Fail("Invalid user identity.", "Phiên đăng nhập không hợp lệ."));
        try
        {
            var updated = await postService.UpdateAsync(userId, postId, request, cancellationToken);
            return updated is null
                ? NotFound(ApiResponse<PostResponse>.Fail("Post not found.", "Bài viết không tồn tại hoặc đã bị xóa."))
                : Ok(ApiResponse<PostResponse>.Ok(updated, "Post updated."));
        }
        catch (UnauthorizedAccessException)
        {
            return StatusCode(StatusCodes.Status403Forbidden, ApiResponse<PostResponse>.Fail("Forbidden.", "Chỉ tác giả bài viết mới có thể chỉnh sửa."));
        }
        catch (PostValidationException exception)
        {
            return BadRequest(ApiResponse<PostResponse>.Fail("Invalid post data.", exception.Message));
        }
    }

    [HttpDelete("{postId:int}")]
    [Authorize]
    public async Task<IActionResult> Delete(int postId, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId))
            return Unauthorized(ApiResponse<object>.Fail("Invalid user identity.", "Phiên đăng nhập không hợp lệ."));
        var isAdmin = User.IsInRole("Admin");
        var result = await postService.DeleteAsync(userId, isAdmin, postId, cancellationToken);
        if (!result.Found)
            return NotFound(ApiResponse<object>.Fail("Post not found.", "Bài viết không tồn tại hoặc đã bị xóa."));
        if (result.Forbidden)
            return StatusCode(StatusCodes.Status403Forbidden, ApiResponse<object>.Fail("Forbidden.", "Bạn không có quyền xóa bài viết này."));
        return Ok(ApiResponse<object>.Ok(new { postId }, "Post deleted."));
    }

    [HttpPost("{postId:int}/tags")]
    [Authorize(Roles = "Shopper,Merchant")]
    public async Task<IActionResult> AddTag(int postId, [FromBody] AddProductTagRequest request, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId)) return Unauthorized(ApiResponse<ProductTagResponse>.Fail("Invalid user identity.", "The authenticated token has no valid UserId claim."));
        try
        {
            var tag = await postService.AddTagAsync(userId, postId, request, cancellationToken);
            return tag is null
                ? NotFound(ApiResponse<ProductTagResponse>.Fail("Post not found.", "The post does not exist."))
                : StatusCode(StatusCodes.Status201Created, ApiResponse<ProductTagResponse>.Ok(tag, "Product tag added."));
        }
        catch (UnauthorizedAccessException)
        {
            return StatusCode(StatusCodes.Status403Forbidden, ApiResponse<ProductTagResponse>.Fail("Forbidden.", "Only the post owner can add product tags."));
        }
        catch (PostValidationException exception)
        {
            return BadRequest(ApiResponse<ProductTagResponse>.Fail("Invalid product tag.", exception.Message));
        }
    }

    [HttpGet("{postId:int}/tags")]
    [AllowAnonymous]
    public async Task<IActionResult> GetTags(int postId, CancellationToken cancellationToken)
    {
        var tags = await postService.GetTagsAsync(postId, cancellationToken);
        return tags is null
            ? NotFound(ApiResponse<IReadOnlyList<ProductTagResponse>>.Fail("Post not found.", "The post does not exist or is not publicly available."))
            : Ok(ApiResponse<IReadOnlyList<ProductTagResponse>>.Ok(tags, "Product tags retrieved."));
    }

    [HttpDelete("{postId:int}/tags/{tagId:int}")]
    [Authorize(Roles = "Shopper,Merchant")]
    public async Task<IActionResult> DeleteTag(int postId, int tagId, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId)) return Unauthorized(ApiResponse<object>.Fail("Invalid user identity.", "The authenticated token has no valid UserId claim."));
        var result = await postService.DeleteTagAsync(userId, postId, tagId, cancellationToken);
        if (!result.Found) return NotFound(ApiResponse<object>.Fail("Tag not found.", "The post or tag does not exist."));
        if (result.Forbidden) return StatusCode(StatusCodes.Status403Forbidden, ApiResponse<object>.Fail("Forbidden.", "Only the post owner can delete product tags."));
        return Ok(ApiResponse<object>.Ok(new { }, "Product tag deleted."));
    }


    [HttpPost("{postId:int}/likes")]
    [Authorize]
    public async Task<IActionResult> Like(int postId, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId)) return Unauthorized(ApiResponse<PostLikeResponse>.Fail("Invalid user identity.", "The authenticated token has no valid UserId claim."));
        try
        {
            var result = await engagementService.LikePostAsync(userId, postId, cancellationToken);
            return result is null
                ? NotFound(ApiResponse<PostLikeResponse>.Fail("Post not found.", "The post does not exist or is not publicly available."))
                : Ok(ApiResponse<PostLikeResponse>.Ok(result, "Post liked."));
        }
        catch (UnauthorizedAccessException)
        {
            return Unauthorized(ApiResponse<PostLikeResponse>.Fail("Account unavailable.", "The authenticated account is not active."));
        }
    }

    [HttpDelete("{postId:int}/likes")]
    [Authorize]
    public async Task<IActionResult> Unlike(int postId, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId)) return Unauthorized(ApiResponse<PostLikeResponse>.Fail("Invalid user identity.", "The authenticated token has no valid UserId claim."));
        try
        {
            var result = await engagementService.UnlikePostAsync(userId, postId, cancellationToken);
            return result is null
                ? NotFound(ApiResponse<PostLikeResponse>.Fail("Post not found.", "The post does not exist or is not publicly available."))
                : Ok(ApiResponse<PostLikeResponse>.Ok(result, "Post unliked."));
        }
        catch (UnauthorizedAccessException)
        {
            return Unauthorized(ApiResponse<PostLikeResponse>.Fail("Account unavailable.", "The authenticated account is not active."));
        }
    }

    [HttpGet("{postId:int}/likes/status")]
    [Authorize]
    public async Task<IActionResult> GetLikeStatus(int postId, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId)) return Unauthorized(ApiResponse<PostLikeResponse>.Fail("Invalid user identity.", "The authenticated token has no valid UserId claim."));
        try
        {
            var result = await engagementService.GetLikeStatusAsync(userId, postId, cancellationToken);
            return result is null
                ? NotFound(ApiResponse<PostLikeResponse>.Fail("Post not found.", "The post does not exist or is not publicly available."))
                : Ok(ApiResponse<PostLikeResponse>.Ok(result, "Like status retrieved."));
        }
        catch (UnauthorizedAccessException)
        {
            return Unauthorized(ApiResponse<PostLikeResponse>.Fail("Account unavailable.", "The authenticated account is not active."));
        }
    }

    [HttpPost("{postId:int}/save")]
    [HttpPost("{postId:int}/saves")]
    [Authorize]
    public async Task<IActionResult> Save(int postId, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId)) return Unauthorized(ApiResponse<PostSaveResponse>.Fail("Invalid user identity.", "The authenticated token has no valid UserId claim."));
        try
        {
            var result = await engagementService.SavePostAsync(userId, postId, cancellationToken);
            return result is null
                ? NotFound(ApiResponse<PostSaveResponse>.Fail("Post not found.", "The post does not exist or is not publicly available."))
                : Ok(ApiResponse<PostSaveResponse>.Ok(result, "Post saved."));
        }
        catch (UnauthorizedAccessException)
        {
            return Unauthorized(ApiResponse<PostSaveResponse>.Fail("Account unavailable.", "The authenticated account is not active."));
        }
    }

    [HttpDelete("{postId:int}/save")]
    [HttpDelete("{postId:int}/saves")]
    [Authorize]
    public async Task<IActionResult> Unsave(int postId, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId)) return Unauthorized(ApiResponse<PostSaveResponse>.Fail("Invalid user identity.", "The authenticated token has no valid UserId claim."));
        try
        {
            var result = await engagementService.UnsavePostAsync(userId, postId, cancellationToken);
            return result is null
                ? NotFound(ApiResponse<PostSaveResponse>.Fail("Post not found.", "The post does not exist or is not publicly available."))
                : Ok(ApiResponse<PostSaveResponse>.Ok(result, "Post unsaved."));
        }
        catch (UnauthorizedAccessException)
        {
            return Unauthorized(ApiResponse<PostSaveResponse>.Fail("Account unavailable.", "The authenticated account is not active."));
        }
    }

    [HttpGet("{postId:int}/save/status")]
    [HttpGet("{postId:int}/saves/status")]
    [Authorize]
    public async Task<IActionResult> GetSaveStatus(int postId, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId)) return Unauthorized(ApiResponse<PostSaveResponse>.Fail("Invalid user identity.", "The authenticated token has no valid UserId claim."));
        try
        {
            var result = await engagementService.GetSaveStatusAsync(userId, postId, cancellationToken);
            return result is null
                ? NotFound(ApiResponse<PostSaveResponse>.Fail("Post not found.", "The post does not exist or is not publicly available."))
                : Ok(ApiResponse<PostSaveResponse>.Ok(result, "Save status retrieved."));
        }
        catch (UnauthorizedAccessException)
        {
            return Unauthorized(ApiResponse<PostSaveResponse>.Fail("Account unavailable.", "The authenticated account is not active."));
        }
    }

    [HttpGet("{postId:int}/comments")]
    [Authorize]
    public async Task<IActionResult> GetComments(int postId, [FromQuery, Range(1, 1_000_000)] int page = 1, [FromQuery, Range(1, 100)] int pageSize = 20, CancellationToken cancellationToken = default)
    {
        var result = await engagementService.GetCommentsAsync(postId, page, pageSize, cancellationToken);
        return result is null
            ? NotFound(ApiResponse<PagedCommentsResponse>.Fail("Post not found.", "The post does not exist or is not publicly available."))
            : Ok(ApiResponse<PagedCommentsResponse>.Ok(result, "Comments retrieved."));
    }

    [HttpPost("{postId:int}/comments")]
    [Authorize]
    public async Task<IActionResult> AddComment(int postId, [FromBody] CreateCommentRequest request, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId)) return Unauthorized(ApiResponse<CommentResponse>.Fail("Invalid user identity.", "The authenticated token has no valid UserId claim."));
        try
        {
            var parentId = request.ParentCommentId ?? request.ParentId;
            var result = await engagementService.AddCommentAsync(userId, postId, request.Content, parentId, cancellationToken);
            return result is null
                ? NotFound(ApiResponse<CommentResponse>.Fail("Post not found.", "The post does not exist or is not publicly available."))
                : StatusCode(StatusCodes.Status201Created, ApiResponse<CommentResponse>.Ok(result, "Comment created."));
        }
        catch (UnauthorizedAccessException)
        {
            return Unauthorized(ApiResponse<CommentResponse>.Fail("Account unavailable.", "The authenticated account is not active."));
        }
        catch (CommunityValidationException exception)
        {
            return BadRequest(ApiResponse<CommentResponse>.Fail("Invalid comment.", exception.Message));
        }
    }

    [HttpGet("{postId:int}/comments/{commentId:int}/likes/status")]
    [HttpPost("{postId:int}/comments/{commentId:int}/likes")]
    [HttpDelete("{postId:int}/comments/{commentId:int}/likes")]
    [Authorize]
    public async Task<IActionResult> CommentLike(int postId, int commentId, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId)) return Unauthorized(ApiResponse<CommentLikeResponse>.Fail("Invalid user identity."));
        bool? liked = HttpMethods.IsGet(Request.Method) ? null : HttpMethods.IsPost(Request.Method);
        var result = await engagementService.SetCommentLikeAsync(userId, postId, commentId, liked, cancellationToken);
        return result is null ? NotFound(ApiResponse<CommentLikeResponse>.Fail("Comment not found.")) : Ok(ApiResponse<CommentLikeResponse>.Ok(result, "Comment like status updated."));
    }

    [HttpDelete("{postId:int}/comments/{commentId:int}")]
    [Authorize]
    public async Task<IActionResult> DeleteComment(int postId, int commentId, CancellationToken cancellationToken)
    {
        if (!AuthenticatedUserResolver.TryGetUserId(User, out var userId)) return Unauthorized(ApiResponse<object>.Fail("Invalid user identity.", "The authenticated token has no valid UserId claim."));
        var result = await engagementService.DeleteCommentAsync(userId, User.IsInRole("Admin"), postId, commentId, cancellationToken);
        if (!result.Found) return NotFound(ApiResponse<object>.Fail("Comment not found.", "The comment or publicly available post does not exist."));
        if (result.Forbidden) return StatusCode(StatusCodes.Status403Forbidden, ApiResponse<object>.Fail("Forbidden.", "Only the comment owner or an Admin can delete this comment."));
        return Ok(ApiResponse<object>.Ok(new { }, "Comment deleted."));
    }
}
