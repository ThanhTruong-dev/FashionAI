using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;
using FashionAI.Core.Interfaces;
using Microsoft.Extensions.Configuration;

namespace FashionAI.Infrastructure.Services;

public sealed class FacebookIdentityVerifier(HttpClient httpClient, IConfiguration configuration) : IFacebookIdentityVerifier
{
    private readonly string _appId = configuration["Auth:FacebookAppId"] ?? string.Empty;
    private readonly string _appSecret = configuration["Auth:FacebookAppSecret"] ?? string.Empty;
    private static readonly JsonSerializerOptions JsonOptions = new(JsonSerializerDefaults.Web);

    public async Task<FacebookIdentity?> VerifyAccessTokenAsync(string accessToken, CancellationToken cancellationToken)
    {
        if (string.IsNullOrWhiteSpace(accessToken))
            return null;

        if (string.IsNullOrWhiteSpace(_appId) || string.IsNullOrWhiteSpace(_appSecret))
            throw new InvalidOperationException("Facebook login is not configured.");

        var appAccessToken = $"{_appId}|{_appSecret}";
        var debugPath = $"debug_token?input_token={Uri.EscapeDataString(accessToken)}&access_token={Uri.EscapeDataString(appAccessToken)}";
        using var debugResponse = await httpClient.GetAsync(debugPath, cancellationToken);
        if (debugResponse.StatusCode is HttpStatusCode.BadRequest or HttpStatusCode.Unauthorized or HttpStatusCode.Forbidden)
            return null;
        if (!debugResponse.IsSuccessStatusCode)
            return null;

        var debugResult = await debugResponse.Content.ReadFromJsonAsync<FacebookDebugResponse>(JsonOptions, cancellationToken);
        var token = debugResult?.Data;
        if (token is null || !token.IsValid || !string.Equals(token.AppId, _appId, StringComparison.Ordinal) || string.IsNullOrWhiteSpace(token.UserId) ||
            (token.ExpiresAt > 0 && DateTimeOffset.FromUnixTimeSeconds(token.ExpiresAt) <= DateTimeOffset.UtcNow))
            return null;

        // The current Meta app is not granted the `email` permission. Requesting
        // it here makes Graph API reject the whole profile request, so use the
        // verified Facebook subject and optional public profile fields only.
        var profilePath = $"me?fields=id,name,picture.type(large)&access_token={Uri.EscapeDataString(accessToken)}";
        using var profileResponse = await httpClient.GetAsync(profilePath, cancellationToken);
        if (profileResponse.StatusCode is HttpStatusCode.BadRequest or HttpStatusCode.Unauthorized or HttpStatusCode.Forbidden)
            return null;
        if (!profileResponse.IsSuccessStatusCode)
            return null;

        var profile = await profileResponse.Content.ReadFromJsonAsync<FacebookProfileResponse>(JsonOptions, cancellationToken);
        if (profile is null || profile.Id != token.UserId)
            return null;

        return new FacebookIdentity(profile.Id, profile.Email, profile.Name, profile.Picture?.Data?.Url);
    }

    private sealed class FacebookDebugResponse
    {
        [JsonPropertyName("data")]
        public FacebookTokenData? Data { get; init; }
    }

    private sealed class FacebookTokenData
    {
        [JsonPropertyName("app_id")]
        public string AppId { get; init; } = string.Empty;

        [JsonPropertyName("user_id")]
        public string UserId { get; init; } = string.Empty;

        [JsonPropertyName("is_valid")]
        public bool IsValid { get; init; }

        [JsonPropertyName("expires_at")]
        public long ExpiresAt { get; init; }
    }

    private sealed class FacebookProfileResponse
    {
        [JsonPropertyName("id")]
        public string Id { get; init; } = string.Empty;

        [JsonPropertyName("name")]
        public string? Name { get; init; }

        [JsonPropertyName("email")]
        public string? Email { get; init; }

        [JsonPropertyName("picture")]
        public FacebookPicture? Picture { get; init; }
    }

    private sealed class FacebookPicture
    {
        [JsonPropertyName("data")]
        public FacebookPictureData? Data { get; init; }
    }

    private sealed class FacebookPictureData
    {
        [JsonPropertyName("url")]
        public string? Url { get; init; }
    }
}
