using System.Data.Common;
using System.Net;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using FashionAI.Core.Contracts.Catalog;
using FashionAI.Core.Common;
using Microsoft.Data.SqlClient;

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

    public AiRecommendationService(
        HttpClient httpClient,
        IRecommendationProductService productService,
        ILogger<AiRecommendationService> logger)
    {
        _httpClient = httpClient;
        _productService = productService;
        _logger = logger;
    }

    public async Task<AiRecommendationResponse> GetRecommendationsAsync(
        UserPreferences? preferences = null,
        ProductFilters? filters = null,
        string? bodyShape = "unknown",
        string source = "all",
        string? marketplace = null,
        int limit = 1000,
        CancellationToken cancellationToken = default)
    {
        var normalizedSource = source?.Trim().ToLowerInvariant() ?? "all";
        var normalizedMarketplace = marketplace?.Trim().ToLowerInvariant();
        var normalizedShape = NormalizeBodyShape(bodyShape);

        var (candidateProducts, catalogStatus) = await LoadCandidatesAndStatusAsync(limit, normalizedSource, normalizedMarketplace, cancellationToken);

        var requestPayload = new AiRecommendationRequest(
            Products: candidateProducts,
            Preferences: preferences ?? new UserPreferences(),
            Filters: filters ?? new ProductFilters(),
            CatalogStatus: catalogStatus,
            BodyShape: normalizedShape);

        var jsonString = JsonSerializer.Serialize(requestPayload, JsonOptions);
        using var requestMessage = new HttpRequestMessage(HttpMethod.Post, "v1/recommendations")
        {
            Content = new StringContent(jsonString, Encoding.UTF8, "application/json")
        };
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
        CancellationToken cancellationToken = default)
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

        var (candidateProducts, catalogStatus) = await LoadCandidatesAndStatusAsync(limit, normalizedSource, normalizedMarketplace, cancellationToken);

        var productsJson = SerializeProductsBounded(candidateProducts);
        var preferencesJson = JsonSerializer.Serialize(preferences ?? new UserPreferences(), JsonOptions);
        var filtersJson = JsonSerializer.Serialize(filters ?? new ProductFilters(), JsonOptions);
        var catalogStatusJson = JsonSerializer.Serialize(catalogStatus, JsonOptions);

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

        using var requestMessage = new HttpRequestMessage(HttpMethod.Post, "v1/analyze-and-recommend")
        {
            Content = multipart
        };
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
        int limit, string source, string? marketplace, CancellationToken cancellationToken)
    {
        try
        {
            var products = await _productService.GetCandidateProductsAsync(limit, source, marketplace, cancellationToken);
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
            count = Math.Max(1, (int)(count * 0.8));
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
            var result = JsonSerializer.Deserialize<AiRecommendationResponse>(body, JsonOptions);
            if (result is null)
            {
                throw new AiServiceException(HttpStatusCode.BadGateway, "invalid_ai_response",
                    "AI service returned empty response payload.");
            }
            return result;
        }
        catch (JsonException ex)
        {
            _logger.LogError(ex, "Failed to deserialize AI recommendation response: {Body}", body);
            throw new AiServiceException(HttpStatusCode.BadGateway, "invalid_ai_response",
                "Failed to deserialize response from AI Service.", ex);
        }
    }
}
