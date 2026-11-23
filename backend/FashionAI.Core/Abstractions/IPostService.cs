using FashionAI.Core.DTOs.Posts;

namespace FashionAI.Core.Abstractions;

public interface IPostService
{
    Task<PostResponse> CreateAsync(int userId, CreatePostRequest request, CancellationToken cancellationToken);
    Task<PagedPostsResponse> GetPageAsync(int page, int pageSize, int? authorId, int? currentUserId, CancellationToken cancellationToken);
    Task<PostResponse?> GetByIdAsync(int postId, int? currentUserId, CancellationToken cancellationToken);
    Task<PagedPostsResponse> GetSavedPostsAsync(int userId, int page, int pageSize, CancellationToken cancellationToken);
    Task<IReadOnlyList<ProductTagResponse>?> GetTagsAsync(int postId, CancellationToken cancellationToken);
    Task<ProductTagResponse?> AddTagAsync(int userId, int postId, AddProductTagRequest request, CancellationToken cancellationToken);
    Task<PostServiceResult> DeleteTagAsync(int userId, int postId, int tagId, CancellationToken cancellationToken);
    Task<PostResponse?> UpdateAsync(int userId, int postId, UpdatePostRequest request, CancellationToken cancellationToken);
    Task<PostServiceResult> DeleteAsync(int userId, bool isAdmin, int postId, CancellationToken cancellationToken);
}

public sealed record PostServiceResult(bool Found, bool Forbidden);

public sealed class PostValidationException(string message) : Exception(message);
