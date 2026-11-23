using System.Net.Http.Json;
using System.Text.Json;
using FashionAI.Core.Abstractions;
using FashionAI.Core.DTOs.Posts;

namespace FashionAI.Infrastructure.Services;

public sealed class PostModerationClient(HttpClient httpClient) : IPostModerationClient
{
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);

    public async Task<PostModerationResult> ModerateAsync(string caption, IReadOnlyList<string> imageUrls, CancellationToken cancellationToken)
    {
        var request = new PostModerationRequest { Caption = caption, ImageUrls = imageUrls };
        using var response = await httpClient.PostAsJsonAsync("api/v1/ai/moderate-post", request, JsonOptions, cancellationToken);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<PostModerationResult>(JsonOptions, cancellationToken);
        return result ?? throw new InvalidOperationException("AI moderation returned an empty response.");
    }
}
