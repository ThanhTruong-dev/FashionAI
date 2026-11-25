using FashionAI.Core.DTOs.Posts;

namespace FashionAI.Core.Abstractions;

public interface IPostModerationClient
{
    Task<PostModerationResult> ModerateAsync(string caption, IReadOnlyList<string> imageUrls, CancellationToken cancellationToken);
    Task<CommentModerationResult> ModerateCommentAsync(string content, CancellationToken cancellationToken);
}
