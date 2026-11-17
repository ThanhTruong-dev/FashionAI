using System.Net;
using FashionAI.Core.Contracts.Catalog;

namespace FashionAI.Infrastructure.Services;

public sealed class HmCatalogImageService(HttpClient httpClient) : IHmCatalogImageService
{
    private const int MaxImageSizeBytes = 10 * 1024 * 1024;
    private static readonly TimeSpan DownloadTimeout = TimeSpan.FromSeconds(15);
    private const string UnavailableMessage = "Ảnh sản phẩm hiện chưa tải được. Vui lòng thử lại sau.";

    public async Task<HmCatalogImage?> GetImageAsync(string articleId, CancellationToken cancellationToken = default)
    {
        if (articleId.Length is < 6 or > 12 || articleId.Any(c => c is < '0' or > '9'))
        {
            throw new ArgumentException("The article ID must contain 6 to 12 ASCII digits.", nameof(articleId));
        }

        // This deadline includes the response body, which HttpClient.Timeout does
        // not cover when using ResponseHeadersRead.
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        deadline.CancelAfter(DownloadTimeout);
        try
        {
            using var response = await httpClient.GetAsync($"v1/hm-images/{articleId}.jpg",
                HttpCompletionOption.ResponseHeadersRead, deadline.Token);
            if (response.StatusCode == HttpStatusCode.NotFound)
            {
                return null;
            }

            if (response.StatusCode != HttpStatusCode.OK ||
                !string.Equals(response.Content.Headers.ContentType?.MediaType, "image/jpeg", StringComparison.OrdinalIgnoreCase) ||
                response.Content.Headers.ContentLength is <= 0 or > MaxImageSizeBytes)
            {
                throw new HmCatalogImageUnavailableException(UnavailableMessage);
            }

            await using var source = await response.Content.ReadAsStreamAsync(deadline.Token);
            using var destination = new MemoryStream();
            var buffer = new byte[81920];
            int count;
            while ((count = await source.ReadAsync(buffer, deadline.Token)) != 0)
            {
                if (destination.Length + count > MaxImageSizeBytes)
                {
                    throw new HmCatalogImageUnavailableException(UnavailableMessage);
                }
                destination.Write(buffer, 0, count);
            }

            var bytes = destination.ToArray();
            if (bytes.Length < 5 || bytes[0] != 0xff || bytes[1] != 0xd8 || bytes[2] != 0xff ||
                bytes[^2] != 0xff || bytes[^1] != 0xd9)
            {
                throw new HmCatalogImageUnavailableException(UnavailableMessage);
            }

            return new HmCatalogImage(bytes);
        }
        catch (OperationCanceledException exception) when (!cancellationToken.IsCancellationRequested)
        {
            throw new HmCatalogImageUnavailableException(UnavailableMessage, exception);
        }
        catch (Exception exception) when (exception is HttpRequestException or IOException)
        {
            throw new HmCatalogImageUnavailableException(UnavailableMessage, exception);
        }
    }
}
