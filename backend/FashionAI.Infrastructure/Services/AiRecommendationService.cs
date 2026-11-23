using System.Data.Common;
using System.Globalization;
using System.Net;
using System.Net.Http.Headers;
using System.Net.Sockets;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using FashionAI.Core.Contracts.Catalog;
using FashionAI.Core.Contracts.ProductTrends;
using FashionAI.Core.Common;
using Microsoft.Data.SqlClient;
using Microsoft.Extensions.DependencyInjection;

namespace FashionAI.Infrastructure.Services;

public sealed class AiRecommendationService : IAiRecommendationService
{
    private const long MaxImageSizeBytes = 10 * 1024 * 1024; // 10 MiB
    private const int MaxProductsJsonBytes = 512 * 1024;    // 512 KiB
    private static readonly HashSet<string> SupportedMimeTypes = new(StringComparer.OrdinalIgnoreCase)
    {
        "image/jpeg",
        "image/png",
        "image/webp"
    };

    private static readonly HashSet<string> SupportedExtensions = new(StringComparer.OrdinalIgnoreCase)
    {
        ".jpg",
        ".jpeg",
        ".png",
        ".webp"
    };

    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        DefaultIgnoreCondition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull
    };

    private readonly HttpClient _httpClient;
    private readonly IRecommendationProductService _productService;
    private readonly ILogger<AiRecommendationService> _logger;
    private readonly IProductTrendService? _productTrends;

    [ActivatorUtilitiesConstructor]
    public AiRecommendationService(
        HttpClient httpClient,
        IRecommendationProductService productService,
        IProductTrendService productTrends,
        ILogger<AiRecommendationService> logger)
    {
        _httpClient = httpClient;
        _productService = productService;
        _productTrends = productTrends;
        _logger = logger;
    }

    public AiRecommendationService(
        HttpClient httpClient,
        IRecommendationProductService productService,
        ILogger<AiRecommendationService> logger)
        : this(httpClient, productService, null!, logger)
    {
    }

    public async Task<AiRecommendationResponse> GetRecommendationsAsync(
        UserPreferences? preferences = null,
        ProductFilters? filters = null,
        string? bodyShape = "unknown",
        string source = "all",
        string? marketplace = null,
        int limit = 1000,
        CancellationToken cancellationToken = default,
        int topN = 3)
    {
        var normalizedSource = source?.Trim().ToLowerInvariant() ?? "all";
        var normalizedMarketplace = marketplace?.Trim().ToLowerInvariant();
        var normalizedShape = NormalizeBodyShape(bodyShape);

        var (candidateProducts, catalogStatus) = await LoadCandidatesAndStatusAsync(
            limit, normalizedSource, normalizedMarketplace, filters?.MinPrice, filters?.MaxPrice, cancellationToken);

        var requestPayload = new AiRecommendationRequest(
            Products: candidateProducts,
            Preferences: preferences ?? new UserPreferences(),
            Filters: filters ?? new ProductFilters(),
            CatalogStatus: catalogStatus,
            BodyShape: normalizedShape,
            TopN: Math.Clamp(topN, 1, 5));

        var jsonString = JsonSerializer.Serialize(requestPayload, JsonOptions);
        using var requestMessage = new HttpRequestMessage(HttpMethod.Post, "v1/recommendations")
        {
            Content = new StringContent(jsonString, Encoding.UTF8, "application/json")
        };
        requestMessage.Headers.TryAddWithoutValidation("X-Recommendation-Engine", "ml");
        if (normalizedSource == "all")
        {
            requestMessage.Headers.TryAddWithoutValidation("X-Include-Hm-Catalog", "true");
        }

        HttpResponseMessage response;
        try
        {
            response = await _httpClient.SendAsync(requestMessage, cancellationToken);
        }
        catch (OperationCanceledException ex) when (!cancellationToken.IsCancellationRequested)
        {
            _logger.LogError(ex, "Timeout connecting to FastAPI /v1/recommendations.");
            throw new AiServiceTimeoutException("The AI recommendation request timed out. Please try again later.", ex);
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "Cannot reach FastAPI /v1/recommendations at {BaseAddress}.", _httpClient.BaseAddress);
            throw new AiServiceUnavailableException($"AI Service is unreachable at {_httpClient.BaseAddress}.", ex);
        }

        using (response)
        {
            return await HandleAiResponseAsync(response, cancellationToken);
        }
    }

    public async Task<AiRecommendationResponse> AnalyzeAndRecommendAsync(
        Stream? imageStream = null,
        string? fileName = null,
        string? contentType = null,
        BodyMeasurements? measurements = null,
        UserPreferences? preferences = null,
        ProductFilters? filters = null,
        string source = "all",
        string? marketplace = null,
        int limit = 1000,
        CancellationToken cancellationToken = default,
        int topN = 3)
    {
        var hasImage = imageStream != null && (!imageStream.CanSeek || imageStream.Length > 0);
        var hasMeasurements = measurements != null && (measurements.Bust.HasValue || measurements.Waist.HasValue || measurements.Hip.HasValue);

        if (!hasImage && !hasMeasurements)
        {
            throw new AiServiceException(HttpStatusCode.UnprocessableEntity, "missing_input",
                "Vui lòng cung cấp ảnh toàn thân hoặc số đo 3 vòng (ngực, eo, hông).");
        }

        if (hasImage)
        {
            ValidateImage(imageStream!, fileName ?? "input.jpg", contentType ?? "image/jpeg");
        }

        var normalizedSource = source?.Trim().ToLowerInvariant() ?? "all";
        var normalizedMarketplace = marketplace?.Trim().ToLowerInvariant();

        var (candidateProducts, catalogStatus) = await LoadCandidatesAndStatusAsync(
            limit, normalizedSource, normalizedMarketplace, filters?.MinPrice, filters?.MaxPrice, cancellationToken);

        var productsJson = SerializeProductsBounded(candidateProducts);
        var preferencesJson = JsonSerializer.Serialize(preferences ?? new UserPreferences(), JsonOptions);
        var filtersJson = JsonSerializer.Serialize(filters ?? new ProductFilters(), JsonOptions);
        var catalogStatusJson = JsonSerializer.Serialize(catalogStatus, JsonOptions);
        var topNValue = Math.Clamp(topN, 1, 5);

        using var multipart = new MultipartFormDataContent();

        // 1. Image stream content if provided
        if (hasImage)
        {
            var imageContent = new StreamContent(imageStream!);
            var mime = contentType?.Trim().ToLowerInvariant() ?? "image/jpeg";
            imageContent.Headers.ContentType = new MediaTypeHeaderValue(mime);
            multipart.Add(imageContent, "image", Path.GetFileName(string.IsNullOrWhiteSpace(fileName) ? "input.jpg" : fileName));
        }

        // 2. Measurements JSON if provided
        if (hasMeasurements)
        {
            var measurementsJson = JsonSerializer.Serialize(measurements, JsonOptions);
            multipart.Add(new StringContent(measurementsJson, Encoding.UTF8), "measurements");
        }

        // 3. Products JSON text
        multipart.Add(new StringContent(productsJson, Encoding.UTF8), "products");

        // 4. Preferences JSON text
        multipart.Add(new StringContent(preferencesJson, Encoding.UTF8), "preferences");

        // 5. Filters JSON text
        multipart.Add(new StringContent(filtersJson, Encoding.UTF8), "filters");

        // 6. Catalog status JSON text
        multipart.Add(new StringContent(catalogStatusJson, Encoding.UTF8), "catalog_status");

        // 6. Requested number of outfits
        multipart.Add(new StringContent(topNValue.ToString(CultureInfo.InvariantCulture), Encoding.UTF8), "top_n");

        using var requestMessage = new HttpRequestMessage(HttpMethod.Post, "v1/analyze-and-recommend")
        {
            Content = multipart
        };
        requestMessage.Headers.TryAddWithoutValidation("X-Recommendation-Engine", "ml");
        if (normalizedSource == "all")
        {
            requestMessage.Headers.TryAddWithoutValidation("X-Include-Hm-Catalog", "true");
        }

        HttpResponseMessage response;
        try
        {
            response = await _httpClient.SendAsync(requestMessage, cancellationToken);
        }
        catch (OperationCanceledException ex) when (!cancellationToken.IsCancellationRequested)
        {
            _logger.LogError(ex, "Timeout connecting to FastAPI /v1/analyze-and-recommend.");
            throw new AiServiceTimeoutException("The AI analysis request timed out. Please try again later.", ex);
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "Cannot reach FastAPI /v1/analyze-and-recommend at {BaseAddress}.", _httpClient.BaseAddress);
            throw new AiServiceUnavailableException($"AI Service is unreachable at {_httpClient.BaseAddress}.", ex);
        }

        using (response)
        {
            return await HandleAiResponseAsync(response, cancellationToken);
        }
    }

    public async Task<object?> GetTryOn3DStatusAsync(CancellationToken cancellationToken = default)
    {
        HttpResponseMessage response;
        try
        {
            response = await _httpClient.GetAsync("v1/try-on-3d/status", cancellationToken);
        }
        catch (OperationCanceledException ex) when (!cancellationToken.IsCancellationRequested)
        {
            _logger.LogError(ex, "Timeout connecting to FastAPI /v1/try-on-3d/status.");
            throw new AiServiceTimeoutException("The 3D try-on status request timed out.", ex);
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "Cannot reach FastAPI /v1/try-on-3d/status at {BaseAddress}.", _httpClient.BaseAddress);
            throw new AiServiceUnavailableException($"AI Service is unreachable at {_httpClient.BaseAddress}.", ex);
        }

        using (response)
        {
            return await HandleTypedAiResponseAsync<System.Text.Json.Nodes.JsonObject>(response, cancellationToken);
        }
    }

    public async Task<object?> GenerateTryOn3DAsync(
        Stream? garmentStream = null,
        string? garmentFileName = null,
        string? garmentContentType = null,
        string? garmentImageUrl = null,
        string category = "auto",
        string? garmentName = null,
        string bodyShape = "hourglass",
        CancellationToken cancellationToken = default)
    {
        MemoryStream? downloadedGarmentStream = null;
        try
        {
            Stream activeGarmentStream;
            string activeGarmentName;
            string activeGarmentMime;

            if (garmentStream is not null)
            {
                activeGarmentName = string.IsNullOrWhiteSpace(garmentFileName) ? "garment.jpg" : garmentFileName;
                activeGarmentMime = string.IsNullOrWhiteSpace(garmentContentType) ? "image/jpeg" : garmentContentType;
                ValidateImage(garmentStream, activeGarmentName, activeGarmentMime);
                activeGarmentStream = garmentStream;
            }
            else if (!string.IsNullOrWhiteSpace(garmentImageUrl))
            {
                if (TryExtractHmCatalogPath(garmentImageUrl, out var hmRelativePath))
                {
                    (downloadedGarmentStream, activeGarmentName, activeGarmentMime) =
                        await DownloadHmCatalogGarmentImageAsync(hmRelativePath, cancellationToken);
                }
                else
                {
                    (downloadedGarmentStream, activeGarmentName, activeGarmentMime) =
                        await DownloadPublicGarmentImageAsync(garmentImageUrl, cancellationToken);
                }

                ValidateImage(downloadedGarmentStream, activeGarmentName, activeGarmentMime);
                activeGarmentStream = downloadedGarmentStream;
            }
            else
            {
                throw new AiServiceException(HttpStatusCode.UnprocessableEntity, "missing_garment_image",
                    "Vui lòng chọn sản phẩm có ảnh hoặc tải ảnh trang phục lên để mặc thử 3D.");
            }

            using var multipart = new MultipartFormDataContent();

            var garmentContent = new StreamContent(activeGarmentStream);
            garmentContent.Headers.ContentType = new MediaTypeHeaderValue(activeGarmentMime.Trim().ToLowerInvariant());
            multipart.Add(garmentContent, "garment_image", Path.GetFileName(activeGarmentName));

            var normalizedCat = string.IsNullOrWhiteSpace(category) ? "auto" : category.Trim().ToLowerInvariant();
            multipart.Add(new StringContent(normalizedCat, Encoding.UTF8), "category");

            if (!string.IsNullOrWhiteSpace(garmentName))
            {
                multipart.Add(new StringContent(garmentName.Trim(), Encoding.UTF8), "garment_name");
            }

            var normalizedShape = string.IsNullOrWhiteSpace(bodyShape) ? "hourglass" : bodyShape.Trim().ToLowerInvariant();
            multipart.Add(new StringContent(normalizedShape, Encoding.UTF8), "body_shape");

            HttpResponseMessage response;
            try
            {
                response = await _httpClient.PostAsync("v1/try-on-3d", multipart, cancellationToken);
            }
            catch (OperationCanceledException ex) when (!cancellationToken.IsCancellationRequested)
            {
                _logger.LogError(ex, "Timeout connecting to FastAPI /v1/try-on-3d.");
                throw new AiServiceTimeoutException("Quá trình tạo chất liệu mặc thử 3D bị quá thời gian chờ. Vui lòng thử lại.", ex);
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "Cannot reach FastAPI /v1/try-on-3d at {BaseAddress}.", _httpClient.BaseAddress);
                throw new AiServiceUnavailableException($"AI Service is unreachable at {_httpClient.BaseAddress}.", ex);
            }

            using (response)
            {
                return await HandleTypedAiResponseAsync<System.Text.Json.Nodes.JsonObject>(response, cancellationToken);
            }
        }
        finally
        {
            downloadedGarmentStream?.Dispose();
        }
    }

    public async Task<object?> GetTryOn2DStatusAsync(CancellationToken cancellationToken = default)
    {
        HttpResponseMessage response;
        try
        {
            response = await _httpClient.GetAsync("v1/try-on-2d/status", cancellationToken);
        }
        catch (OperationCanceledException ex) when (!cancellationToken.IsCancellationRequested)
        {
            _logger.LogError(ex, "Timeout connecting to FastAPI /v1/try-on-2d/status.");
            throw new AiServiceTimeoutException("The 2D try-on status request timed out.", ex);
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "Cannot reach FastAPI /v1/try-on-2d/status at {BaseAddress}.", _httpClient.BaseAddress);
            throw new AiServiceUnavailableException($"AI Service is unreachable at {_httpClient.BaseAddress}.", ex);
        }

        using (response)
        {
            return await HandleTypedAiResponseAsync<System.Text.Json.Nodes.JsonObject>(response, cancellationToken);
        }
    }

    public async Task<object?> GenerateTryOn2DAsync(
        Stream personStream,
        string? personFileName = null,
        string? personContentType = null,
        Stream? garmentStream = null,
        string? garmentFileName = null,
        string? garmentContentType = null,
        string? garmentImageUrl = null,
        string category = "auto",
        string? garmentName = null,
        CancellationToken cancellationToken = default)
    {
        var activePersonName = string.IsNullOrWhiteSpace(personFileName) ? "person.jpg" : personFileName;
        var activePersonMime = string.IsNullOrWhiteSpace(personContentType) ? "image/jpeg" : personContentType;
        ValidateImage(personStream, activePersonName, activePersonMime);

        MemoryStream? downloadedGarmentStream = null;
        try
        {
            Stream activeGarmentStream;
            string activeGarmentName;
            string activeGarmentMime;

            if (garmentStream is not null)
            {
                activeGarmentName = string.IsNullOrWhiteSpace(garmentFileName) ? "garment.jpg" : garmentFileName;
                activeGarmentMime = string.IsNullOrWhiteSpace(garmentContentType) ? "image/jpeg" : garmentContentType;
                ValidateImage(garmentStream, activeGarmentName, activeGarmentMime);
                activeGarmentStream = garmentStream;
            }
            else if (!string.IsNullOrWhiteSpace(garmentImageUrl))
            {
                if (TryExtractHmCatalogPath(garmentImageUrl, out var hmRelativePath))
                {
                    (downloadedGarmentStream, activeGarmentName, activeGarmentMime) =
                        await DownloadHmCatalogGarmentImageAsync(hmRelativePath, cancellationToken);
                }
                else
                {
                    (downloadedGarmentStream, activeGarmentName, activeGarmentMime) =
                        await DownloadPublicGarmentImageAsync(garmentImageUrl, cancellationToken);
                }

                ValidateImage(downloadedGarmentStream, activeGarmentName, activeGarmentMime);
                activeGarmentStream = downloadedGarmentStream;
            }
            else
            {
                throw new AiServiceException(HttpStatusCode.UnprocessableEntity, "missing_garment_image",
                    "Vui lòng chọn sản phẩm có ảnh hoặc tải ảnh trang phục lên để mặc thử 2D.");
            }

            using var multipart = new MultipartFormDataContent();

            var personContent = new StreamContent(personStream);
            personContent.Headers.ContentType = new MediaTypeHeaderValue(activePersonMime.Trim().ToLowerInvariant());
            multipart.Add(personContent, "person_image", Path.GetFileName(activePersonName));

            var garmentContent = new StreamContent(activeGarmentStream);
            garmentContent.Headers.ContentType = new MediaTypeHeaderValue(activeGarmentMime.Trim().ToLowerInvariant());
            multipart.Add(garmentContent, "garment_image", Path.GetFileName(activeGarmentName));

            var normalizedCat = string.IsNullOrWhiteSpace(category) ? "auto" : category.Trim().ToLowerInvariant();
            multipart.Add(new StringContent(normalizedCat, Encoding.UTF8), "category");

            if (!string.IsNullOrWhiteSpace(garmentName))
            {
                multipart.Add(new StringContent(garmentName.Trim(), Encoding.UTF8), "garment_name");
            }

            HttpResponseMessage response;
            try
            {
                response = await _httpClient.PostAsync("v1/try-on-2d", multipart, cancellationToken);
            }
            catch (OperationCanceledException ex) when (!cancellationToken.IsCancellationRequested)
            {
                _logger.LogError(ex, "Timeout connecting to FastAPI /v1/try-on-2d.");
                throw new AiServiceTimeoutException("Quá trình ghép ảnh mặc thử 2D bị quá thời gian chờ. Vui lòng thử lại.", ex);
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "Cannot reach FastAPI /v1/try-on-2d at {BaseAddress}.", _httpClient.BaseAddress);
                throw new AiServiceUnavailableException($"AI Service is unreachable at {_httpClient.BaseAddress}.", ex);
            }

            using (response)
            {
                return await HandleTypedAiResponseAsync<System.Text.Json.Nodes.JsonObject>(response, cancellationToken);
            }
        }
        finally
        {
            downloadedGarmentStream?.Dispose();
        }
    }

    private static bool TryExtractHmCatalogPath(string rawUrl, out string relativePath)
    {
        relativePath = string.Empty;
        var candidatePath = rawUrl.Trim();
        if (Uri.TryCreate(candidatePath, UriKind.Absolute, out var uri))
        {
            candidatePath = uri.AbsolutePath;
        }

        if (Regex.IsMatch(candidatePath, @"^/?v1/hm-images/\d{6,12}\.jpg$", RegexOptions.IgnoreCase))
        {
            relativePath = candidatePath.TrimStart('/');
            return true;
        }

        return false;
    }

    private async Task<(MemoryStream Stream, string FileName, string ContentType)> DownloadHmCatalogGarmentImageAsync(
        string hmRelativePath, CancellationToken cancellationToken)
    {
        HttpResponseMessage response;
        try
        {
            response = await _httpClient.GetAsync(hmRelativePath, HttpCompletionOption.ResponseHeadersRead, cancellationToken);
        }
        catch (Exception ex) when (ex is HttpRequestException or OperationCanceledException)
        {
            throw new AiServiceUnavailableException("Không thể tải ảnh sản phẩm H&M từ AI Service.", ex);
        }

        using (response)
        {
            if (!response.IsSuccessStatusCode)
            {
                throw new AiServiceException(HttpStatusCode.BadGateway, "hm_garment_download_failed",
                    $"Không tìm thấy ảnh sản phẩm H&M trên AI Service (HTTP {(int)response.StatusCode}).");
            }

            var ms = new MemoryStream();
            await using var netStream = await response.Content.ReadAsStreamAsync(cancellationToken);
            await CopyBoundedAsync(netStream, ms, MaxImageSizeBytes, cancellationToken);
            ms.Position = 0;

            var fileName = Path.GetFileName(hmRelativePath);
            var mediaType = response.Content.Headers.ContentType?.MediaType?.Trim().ToLowerInvariant() ?? "image/jpeg";
            return (ms, string.IsNullOrWhiteSpace(fileName) ? "hm_garment.jpg" : fileName, mediaType);
        }
    }

    private static async Task<(MemoryStream Stream, string FileName, string ContentType)> DownloadPublicGarmentImageAsync(
        string rawUrl, CancellationToken cancellationToken)
    {
        if (!Uri.TryCreate(rawUrl.Trim(), UriKind.Absolute, out var uri) ||
            (uri.Scheme != Uri.UriSchemeHttp && uri.Scheme != Uri.UriSchemeHttps) ||
            !string.IsNullOrEmpty(uri.UserInfo) ||
            (uri.Scheme == Uri.UriSchemeHttp && uri.Port != 80) ||
            (uri.Scheme == Uri.UriSchemeHttps && uri.Port != 443))
        {
            throw new AiServiceException(HttpStatusCode.UnprocessableEntity, "invalid_garment_url",
                "URL ảnh trang phục không hợp lệ.");
        }

        var publicAddresses = await ResolvePublicHostAddressesAsync(uri.DnsSafeHost, cancellationToken);

        using var handler = new SocketsHttpHandler
        {
            AllowAutoRedirect = false,
            UseProxy = false,
            ConnectCallback = async (context, connectCancellationToken) =>
            {
                Exception? lastError = null;
                foreach (var address in publicAddresses)
                {
                    var socket = new Socket(address.AddressFamily, SocketType.Stream, ProtocolType.Tcp);
                    try
                    {
                        await socket.ConnectAsync(
                            new IPEndPoint(address, context.DnsEndPoint.Port),
                            connectCancellationToken);
                        return new NetworkStream(socket, ownsSocket: true);
                    }
                    catch (SocketException exception)
                    {
                        lastError = exception;
                        socket.Dispose();
                    }
                    catch
                    {
                        socket.Dispose();
                        throw;
                    }
                }

                throw new HttpRequestException("Could not connect to the validated public image host.", lastError);
            }
        };
        using var client = new HttpClient(handler) { Timeout = TimeSpan.FromSeconds(15) };
        client.DefaultRequestHeaders.UserAgent.ParseAdd("FashionAI-TryOn3D/1.0");

        HttpResponseMessage response;
        try
        {
            response = await client.GetAsync(uri, HttpCompletionOption.ResponseHeadersRead, cancellationToken);
        }
        catch (Exception ex) when (ex is HttpRequestException or OperationCanceledException)
        {
            throw new AiServiceException(HttpStatusCode.BadGateway, "garment_download_failed",
                "Không tải được ảnh trang phục từ đường dẫn sản phẩm. Bạn có thể tải ảnh trang phục trực tiếp lên.", ex);
        }

        using (response)
        {
            if (!response.IsSuccessStatusCode)
            {
                throw new AiServiceException(HttpStatusCode.BadGateway, "garment_download_failed",
                    $"Máy chủ ảnh sản phẩm trả về mã lỗi HTTP {(int)response.StatusCode}.");
            }

            var mediaType = response.Content.Headers.ContentType?.MediaType?.Trim().ToLowerInvariant() ?? "image/jpeg";
            if (!SupportedMimeTypes.Contains(mediaType))
            {
                mediaType = "image/jpeg";
            }

            var ext = mediaType switch
            {
                "image/png" => ".png",
                "image/webp" => ".webp",
                _ => ".jpg"
            };

            var ms = new MemoryStream();
            await using var netStream = await response.Content.ReadAsStreamAsync(cancellationToken);
            await CopyBoundedAsync(netStream, ms, MaxImageSizeBytes, cancellationToken);
            ms.Position = 0;

            return (ms, $"catalog_garment{ext}", mediaType);
        }
    }

    private static async Task<IPAddress[]> ResolvePublicHostAddressesAsync(string host, CancellationToken cancellationToken)
    {
        if (string.Equals(host, "localhost", StringComparison.OrdinalIgnoreCase))
        {
            throw new AiServiceException(HttpStatusCode.UnprocessableEntity, "blocked_garment_host",
                "Không cho phép tải ảnh sản phẩm từ địa chỉ nội bộ.");
        }

        IPAddress[] addresses;
        try
        {
            addresses = IPAddress.TryParse(host, out var literalAddress)
                ? [literalAddress]
                : await Dns.GetHostAddressesAsync(host, cancellationToken);
        }
        catch (ArgumentException ex)
        {
            throw new AiServiceException(HttpStatusCode.UnprocessableEntity, "invalid_garment_url",
                "Tên miền ảnh sản phẩm không hợp lệ.", ex);
        }
        catch (SocketException ex)
        {
            throw new AiServiceException(HttpStatusCode.BadGateway, "garment_dns_failed",
                "Không phân giải được tên miền ảnh sản phẩm.", ex);
        }

        if (addresses.Length == 0 || addresses.Any(IsNonPublicAddress))
        {
            throw new AiServiceException(HttpStatusCode.UnprocessableEntity, "blocked_garment_host",
                "Địa chỉ máy chủ ảnh sản phẩm nằm trong dải mạng nội bộ không được phép.");
        }

        return addresses;
    }

    private static bool IsNonPublicAddress(IPAddress ip)
    {
        if (ip.IsIPv4MappedToIPv6) ip = ip.MapToIPv4();
        if (IPAddress.IsLoopback(ip)) return true;

        if (ip.AddressFamily == AddressFamily.InterNetwork)
        {
            var b = ip.GetAddressBytes();
            return b[0] == 0 ||
                   b[0] == 10 ||
                   b[0] == 127 ||
                   (b[0] == 169 && b[1] == 254) ||
                   (b[0] == 172 && b[1] >= 16 && b[1] <= 31) ||
                   (b[0] == 192 && b[1] == 168) ||
                   (b[0] == 100 && b[1] >= 64 && b[1] <= 127) ||
                   (b[0] == 192 && b[1] == 0 && (b[2] == 0 || b[2] == 2)) ||
                   (b[0] == 192 && b[1] == 88 && b[2] == 99) ||
                   (b[0] == 198 && (b[1] == 18 || b[1] == 19)) ||
                   (b[0] == 198 && b[1] == 51 && b[2] == 100) ||
                   (b[0] == 203 && b[1] == 0 && b[2] == 113) ||
                   b[0] >= 224;
        }

        if (ip.AddressFamily == AddressFamily.InterNetworkV6)
        {
            if (ip.IsIPv6LinkLocal || ip.IsIPv6SiteLocal || ip.IsIPv6Multicast || ip.IsIPv6Teredo) return true;
            var b = ip.GetAddressBytes();
            return (b[0] & 0xE0) != 0x20 ||
                   (b[0] == 0x20 && b[1] == 0x02) ||
                   (b[0] == 0x20 && b[1] == 0x01 && b[2] < 2) ||
                   (b[0] == 0x20 && b[1] == 0x01 && b[2] == 0x0D && b[3] == 0xB8);
        }

        return true;
    }

    private static async Task CopyBoundedAsync(Stream source, Stream destination, long maxBytes, CancellationToken cancellationToken)
    {
        var buffer = new byte[64 * 1024];
        long total = 0;
        while (true)
        {
            var read = await source.ReadAsync(buffer, cancellationToken);
            if (read <= 0) break;
            total += read;
            if (total > maxBytes)
            {
                throw new AiServiceException(HttpStatusCode.RequestEntityTooLarge, "image_too_large",
                    $"Ảnh trang phục vượt quá giới hạn tối đa {maxBytes / (1024 * 1024)} MiB.");
            }
            await destination.WriteAsync(buffer.AsMemory(0, read), cancellationToken);
        }
    }

    private static void ValidateImage(Stream stream, string fileName, string contentType)
    {
        ArgumentNullException.ThrowIfNull(stream);

        if (stream.CanSeek && stream.Length == 0)
        {
            throw new AiServiceException(HttpStatusCode.UnprocessableEntity, "empty_image",
                "The uploaded image file is empty.");
        }

        if (stream.CanSeek && stream.Length > MaxImageSizeBytes)
        {
            throw new AiServiceException(HttpStatusCode.RequestEntityTooLarge, "image_too_large",
                $"Image size ({stream.Length} bytes) exceeds the maximum allowed limit of {MaxImageSizeBytes} bytes (10 MiB).");
        }

        var normalizedMime = contentType?.Trim().ToLowerInvariant() ?? "";
        if (!SupportedMimeTypes.Contains(normalizedMime))
        {
            throw new AiServiceException(HttpStatusCode.UnsupportedMediaType, "unsupported_image_type",
                $"Unsupported image MIME type '{contentType}'. Only JPEG, PNG, and WEBP images are supported.");
        }

        var ext = Path.GetExtension(fileName);
        if (string.IsNullOrEmpty(ext) || !SupportedExtensions.Contains(ext))
        {
            throw new AiServiceException(HttpStatusCode.UnsupportedMediaType, "unsupported_image_type",
                $"Unsupported image extension '{ext}'. Only .jpg, .jpeg, .png, and .webp are supported.");
        }
    }

    private async Task<(IReadOnlyList<RecommendationProduct> Products, CatalogStatus Status)> LoadCandidatesAndStatusAsync(
        int limit,
        string source,
        string? marketplace,
        decimal? minPrice,
        decimal? maxPrice,
        CancellationToken cancellationToken)
    {
        var candidateLimit = Math.Clamp(Math.Max(limit, 500), 1, 1000);
        try
        {
            var products = await _productService.GetCandidateProductsAsync(
                candidateLimit,
                source,
                marketplace,
                cancellationToken,
                minPrice,
                maxPrice);
            return (products, DetermineCatalogStatus(source));
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException or DbException or InvalidOperationException)
        {
            if (source == "sql_server")
            {
                _logger.LogError(ex,
                    "SQL Server catalog query failed when source='sql_server' was explicitly requested: {ErrorMessage}",
                    ex.Message);
                throw;
            }

            _logger.LogError(ex,
                "SQL Server catalog read failed for source='{Source}' (marketplace='{Marketplace}'): {ErrorMessage}. Continuing with H&M Catalog fallback in AI Service.",
                source, marketplace ?? "none", ex.Message);
            return (Array.Empty<RecommendationProduct>(), new CatalogStatus("error", "ok"));
        }
    }

    private static string SerializeProductsBounded(IReadOnlyList<RecommendationProduct> products)
    {
        var count = products.Count;
        while (count > 0)
        {
            var subset = count == products.Count ? products : products.Take(count).ToArray();
            var json = JsonSerializer.Serialize(subset, JsonOptions);
            if (Encoding.UTF8.GetByteCount(json) <= MaxProductsJsonBytes)
            {
                return json;
            }
            var nextCount = (int)(count * 0.8);
            count = nextCount == count ? count - 1 : nextCount;
        }

        return "[]";
    }

    private static CatalogStatus DetermineCatalogStatus(string source) => source switch
    {
        "sql_server" => new CatalogStatus("ok", "not_requested"),
        "external" => new CatalogStatus("not_requested", "ok"),
        _ => new CatalogStatus("ok", "ok")
    };

    private static string NormalizeBodyShape(string? shape)
    {
        var s = shape?.Trim().ToLowerInvariant();
        return s is "apple" or "pear" or "hourglass" or "rectangle" or "inverted_triangle" ? s : "unknown";
    }

    private async Task<AiRecommendationResponse> HandleAiResponseAsync(
        HttpResponseMessage response, CancellationToken cancellationToken)
    {
        var result = await HandleTypedAiResponseAsync<AiRecommendationResponse>(response, cancellationToken);
        return await ApplyProductTrendsAsync(result, cancellationToken);
    }

    private async Task<TResponse> HandleTypedAiResponseAsync<TResponse>(
        HttpResponseMessage response, CancellationToken cancellationToken) where TResponse : class
    {
        var body = await response.Content.ReadAsStringAsync(cancellationToken);

        if (!response.IsSuccessStatusCode)
        {
            _logger.LogWarning("FastAPI returned error status {StatusCode}: {Body}", (int)response.StatusCode, body);

            string errorCode = response.StatusCode switch
            {
                HttpStatusCode.BadRequest => "bad_request",
                HttpStatusCode.RequestEntityTooLarge => "payload_too_large",
                HttpStatusCode.UnsupportedMediaType => "unsupported_media_type",
                HttpStatusCode.UnprocessableEntity => "invalid_contract",
                HttpStatusCode.ServiceUnavailable => "model_unavailable",
                HttpStatusCode.GatewayTimeout => "timeout",
                _ => "ai_analysis_failed"
            };

            string errorMessage = $"AI service returned HTTP {(int)response.StatusCode}";

            try
            {
                using var doc = JsonDocument.Parse(body);
                if (doc.RootElement.TryGetProperty("detail", out var detailElem))
                {
                    if (detailElem.ValueKind == JsonValueKind.Object)
                    {
                        if (detailElem.TryGetProperty("code", out var codeElem) && codeElem.GetString() is { } code)
                            errorCode = code;
                        if (detailElem.TryGetProperty("message", out var msgElem) && msgElem.GetString() is { } msg)
                            errorMessage = msg;
                    }
                    else if (detailElem.ValueKind == JsonValueKind.String && detailElem.GetString() is { } msgStr)
                    {
                        errorMessage = msgStr;
                    }
                }
            }
            catch (JsonException)
            {
                // Body is not JSON; use default error message
            }

            throw new AiServiceException(response.StatusCode, errorCode, errorMessage);
        }

        try
        {
            var result = JsonSerializer.Deserialize<TResponse>(body, JsonOptions);
            if (result is null)
            {
                throw new AiServiceException(HttpStatusCode.BadGateway, "invalid_ai_response",
                    "AI service returned empty response payload.");
            }
            return result;
        }
        catch (JsonException ex)
        {
            _logger.LogError(ex, "Failed to deserialize AI response ({ResponseType}): {Body}", typeof(TResponse).Name, body);
            throw new AiServiceException(HttpStatusCode.BadGateway, "invalid_ai_response",
                "Failed to deserialize response from AI Service.", ex);
        }
    }

    private async Task<AiRecommendationResponse> ApplyProductTrendsAsync(AiRecommendationResponse response, CancellationToken cancellationToken)
    {
        var ids = response.Items.Where(item => item.Source == "sql_server" && int.TryParse(item.ProductId, out _))
            .Select(item => int.Parse(item.ProductId, System.Globalization.CultureInfo.InvariantCulture)).Distinct().ToArray();
        if (ids.Length == 0 || _productTrends is null) return response;
        var trends = await _productTrends.GetRankingDataAsync(ids, cancellationToken);
        var applied = response.Items.Select(item =>
        {
            var visualMatchScore = response.ScoreIsProbability ? Math.Clamp(item.Score * 100d, 0d, 100d) : Math.Clamp(item.Score, 0d, 100d);
            var trend = item.Source == "sql_server" && int.TryParse(item.ProductId, out var id) && trends.TryGetValue(id, out var found)
                ? found : null;
            var sentimentModifier = (double)(trend?.SentimentModifier ?? 0m);
            var boostTier = trend?.ActiveCampaignBoostTier;
            var adsBoostScore = boostTier switch { "Premium" => 20d, "Pro" => 15d, "Standard" => 10d, _ => 0d };
            var finalScore = 0.5d * visualMatchScore + adsBoostScore + sentimentModifier;
            var breakdown = item.ScoreBreakdown.ToDictionary(pair => pair.Key, pair => pair.Value);
            breakdown["visual_match_score"] = visualMatchScore;
            breakdown["visual_match_contribution"] = 0.5d * visualMatchScore;
            breakdown["product_sentiment_modifier"] = sentimentModifier;
            breakdown["campaign_boost"] = adsBoostScore;
            breakdown["final_score"] = finalScore;
            return item with
            {
                Score = finalScore,
                ScoreBreakdown = breakdown,
                IsHotProduct = trend?.IsHotProduct ?? item.IsHotProduct,
                SentimentStatus = trend?.SentimentStatus ?? item.SentimentStatus,
                HotnessScore = trend?.HotnessScore ?? item.HotnessScore,
                CampaignId = trend?.ActiveCampaignId,
                IsSponsored = trend?.ActiveCampaignId.HasValue ?? false,
                BoostTier = boostTier,
                Reason = item.Reason + (trend?.IsHotProduct == true ? " Sản phẩm đang có xu hướng tích cực." : "")
            };
        }).Where(item => item.Source != "sql_server" ||
            !int.TryParse(item.ProductId, out var id) || !trends.TryGetValue(id, out var trend) || trend.NegativePercentage < 50m)
          .OrderByDescending(item => item.Score).ThenBy(item => item.Rank)
          .Select((item, index) => item with { Rank = index + 1 }).ToArray();
        return response with
        {
            Items = applied,
            ReturnedCount = applied.Length,
            Warnings = applied.Length < response.Items.Count ? response.Warnings.Append("severely_negative_products_excluded").ToArray() : response.Warnings
        };
    }
}
