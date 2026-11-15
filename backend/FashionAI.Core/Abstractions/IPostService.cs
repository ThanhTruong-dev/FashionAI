using FashionAI.Core.DTOs.Posts;

namespace FashionAI.Core.Abstractions;

public interface IPostService
{
    Task<PostResponse> CreateAsync(int userId, CreatePostRequest request, CancellationToken cancellationToken);
    Task<PagedPostsResponse> GetPageAsync(int page, int pageSize, int? authorId, CancellationToken cancellationToken);
    Task<PostResponse?> GetByIdAsync(int postId, CancellationToken cancellationToken);
    Task<PagedPostsResponse> GetSavedPostsAsync(int userId, int page, int pageSize, CancellationToken cancellationToken);
    Task<IReadOnlyList<ProductTagResponse>?> GetTagsAsync(int postId, CancellationToken cancellationToken);
    Task<ProductTagResponse?> AddTagAsync(int userId, int postId, AddProductTagRequest request, CancellationToken cancellationToken);
    Task<PostServiceResult> DeleteTagAsync(int userId, int postId, int tagId, CancellationToken cancellationToken);
}

public sealed record PostServiceResult(bool Found, bool Forbidden);

public sealed class PostValidationException(string message) : Exception(message);
