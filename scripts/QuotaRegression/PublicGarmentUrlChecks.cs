using System.Net;
using System.Net.Http.Headers;
using System.Text;
using FashionAI.Core.Common;
using FashionAI.Core.Contracts.Catalog;
using FashionAI.Infrastructure.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace FashionAI.QuotaRegression;

// These exercise the public 3D service entry point. All addresses are literals or
// localhost, so the negative cases need no external DNS or public HTTP access.
internal static class PublicGarmentUrlChecks
{
    public static async Task RunAsync()
    {
        using var handler = new RecordingAiHandler();
        using var client = new HttpClient(handler) { BaseAddress = new Uri("http://ai-service:8000/") };
        var service = new AiRecommendationService(client, new NoProductService(), NullLogger<AiRecommendationService>.Instance);

        string[] blockedHosts =
        [
            "localhost", "127.0.0.1", "127.1", "2130706433", "0x7f000001",
            "0.0.0.0", "10.20.30.40", "172.16.0.1", "172.31.255.254", "192.168.1.1",
            "169.254.169.254", "100.64.0.1", "100.127.255.254", "192.0.0.8", "192.0.2.1",
            "198.18.0.1", "198.19.255.254", "198.51.100.1", "203.0.113.1", "224.0.0.1", "255.255.255.255",
            "[::1]", "[::]", "[::ffff:127.0.0.1]", "[::ffff:192.168.1.1]", "[fe80::1]", "[fc00::1]", "[ff02::1]", "[2001:db8::1]",
            "[64:ff9b::a00:1]", "[100::1]", "[::192.168.1.1]", "[2002:a00:1::1]"
        ];
        foreach (var host in blockedHosts)
        {
            await RejectAsync(service, $"http://{host}/garment.jpg", "blocked_garment_host");
        }
        Require(handler.Requests.Count == 0, $"{blockedHosts.Length} local/private/reserved garment hosts rejected by validation before HTTP or AI inference");

        string[] invalidUrls =
        [
            "/garment.jpg", "file:///C:/garment.jpg", "ftp://127.0.0.1/garment.jpg",
            "http://127.0.0.1:8000/garment.jpg", "https://127.0.0.1:8443/garment.jpg",
            "https://user:password@127.0.0.1/garment.jpg"
        ];
        foreach (var url in invalidUrls)
        {
            await RejectAsync(service, url, "invalid_garment_url");
        }
        Require(handler.Requests.Count == 0, "invalid schemes, credentials and nonstandard ports rejected before HTTP or AI inference");

        // An already-cancelled request must never open a socket. Literal addresses
        // still pass host validation, which guards against overbroad private ranges.
        foreach (var host in new[] { "1.1.1.1", "192.2.1.1", "[2606:4700:4700::1111]", "[2001:4860:4860::8888]" })
        {
            try
            {
                await service.GenerateTryOn3DAsync(garmentImageUrl: $"http://{host}/garment.jpg", cancellationToken: new CancellationToken(canceled: true));
                throw new InvalidOperationException("FAIL: cancelled public URL request unexpectedly completed");
            }
            catch (AiServiceException exception)
            {
                Require(exception.ErrorCode == "garment_download_failed" && exception.StatusCode == HttpStatusCode.BadGateway,
                    $"public host {host} passes address validation before the cancelled HTTP operation");
            }
        }
        Require(handler.Requests.Count == 0, "cancelled public URL checks do not invoke AI inference");

        // A catalog ID is resolved through the configured AI origin; the supplied
        // hostname cannot redirect the backend to an arbitrary image server.
        foreach (var url in new[] { "/v1/hm-images/1234567890.jpg", "http://127.0.0.1/v1/hm-images/1234567890.jpg" })
        {
            var result = await service.GenerateTryOn3DAsync(garmentImageUrl: url);
            Require(result is not null, "catalog image remains available through the configured AI origin");
        }
        Require(handler.Requests.Count == 4 && handler.Requests.All(uri => uri.Host == "ai-service") && handler.MultipartGarmentUploads == 2,
            "catalog URLs fetch only the configured catalog endpoint and send image bytes to 3D");
    }

    private static async Task RejectAsync(AiRecommendationService service, string url, string expectedCode)
    {
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(3));
        try
        {
            await service.GenerateTryOn3DAsync(garmentImageUrl: url, cancellationToken: timeout.Token);
            throw new InvalidOperationException($"FAIL: unsafe garment URL accepted: {url}");
        }
        catch (AiServiceException exception)
        {
            Require(exception.StatusCode == HttpStatusCode.UnprocessableEntity && exception.ErrorCode == expectedCode,
                $"URL {url} rejected with 422/{expectedCode}");
        }
    }

    private static void Require(bool condition, string description)
    {
        if (!condition) throw new InvalidOperationException($"FAIL: {description}");
        Console.WriteLine($"PASS: {description}");
    }

    private sealed class RecordingAiHandler : HttpMessageHandler
    {
        public List<Uri> Requests { get; } = [];
        public int MultipartGarmentUploads { get; private set; }
        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Requests.Add(request.RequestUri!);
            if (request.Method == HttpMethod.Get && request.RequestUri!.AbsolutePath == "/v1/hm-images/1234567890.jpg")
            {
                var content = new ByteArrayContent([0xFF, 0xD8, 0xFF, 0xD9]);
                content.Headers.ContentType = new MediaTypeHeaderValue("image/jpeg");
                return new HttpResponseMessage(HttpStatusCode.OK) { Content = content };
            }
            Require(request.Method == HttpMethod.Post && request.RequestUri!.AbsolutePath == "/v1/try-on-3d",
                "3D request uses the configured endpoint");
            var multipart = request.Content as MultipartFormDataContent;
            Require(multipart is not null, "3D garment is uploaded as multipart data");
            var image = multipart!.Single(part => part.Headers.ContentDisposition?.Name?.Trim('"') == "garment_image");
            Require((await image.ReadAsByteArrayAsync(cancellationToken)).SequenceEqual(new byte[] { 0xFF, 0xD8, 0xFF, 0xD9 }),
                "3D receives the fetched catalog image bytes");
            Require(multipart!.All(part => part.Headers.ContentDisposition?.Name?.Trim('"') != "garment_image_url"),
                "3D cannot refetch the caller's image URL");
            MultipartGarmentUploads++;
            return new HttpResponseMessage(HttpStatusCode.OK)
            {
                Content = new StringContent("{\"status\":\"ok\"}", Encoding.UTF8, "application/json")
            };
        }
    }

    private sealed class NoProductService : IRecommendationProductService
    {
        public Task<RecommendationProductPage> GetPageAsync(
            int page, int pageSize, string source, string? marketplace, CancellationToken token,
            string? search = null, int? categoryId = null, int? styleId = null, decimal? minPrice = null, decimal? maxPrice = null) =>
            throw new NotSupportedException();

        public Task<IReadOnlyList<RecommendationProduct>> GetCandidateProductsAsync(
            int limit = 1000, string source = "all", string? marketplace = null, CancellationToken token = default,
            decimal? minPrice = null, decimal? maxPrice = null) =>
            throw new NotSupportedException();
    }
}
