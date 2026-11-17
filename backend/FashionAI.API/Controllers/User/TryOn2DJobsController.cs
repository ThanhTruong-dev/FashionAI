using System.Net.Http.Headers;
using System.Text.Json;
using System.Text.RegularExpressions;
using FashionAI.Core.Common;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers.User;

[ApiController]
[NonController] // Retired with the 2D product feature; do not register job routes.
[Authorize]
[Route("api/v1/recommendations/try-on-2d/jobs")]
[ResponseCache(NoStore = true, Location = ResponseCacheLocation.None)]
public sealed class TryOn2DJobsController(
    IHttpClientFactory httpClientFactory,
    IConfiguration configuration,
    IWebHostEnvironment environment,
    ILogger<TryOn2DJobsController> logger) : ControllerBase
{
    private const long MaxImageBytes = 10 * 1024 * 1024;
    private const long MaxRequestBytes = 21 * 1024 * 1024;
    private static readonly HashSet<string> ImageTypes = new(StringComparer.OrdinalIgnoreCase)
        { "image/jpeg", "image/png", "image/webp" };
    private static readonly HashSet<string> ImageExtensions = new(StringComparer.OrdinalIgnoreCase)
        { ".jpg", ".jpeg", ".png", ".webp" };
    private static readonly HashSet<string> JobStates = new(StringComparer.Ordinal)
        { "queued", "running", "succeeded", "failed", "cancelled" };

    [HttpPost]
    [Consumes("multipart/form-data")]
    [RequestSizeLimit(MaxRequestBytes)]
    [RequestFormLimits(MultipartBodyLengthLimit = MaxRequestBytes)]
    public async Task<IActionResult> CreateAsync([FromForm] TryOn2DForm form, CancellationToken cancellationToken)
    {
        var personError = ValidateImage(form.PersonImage, "Vui lòng tải ảnh người dùng lên để mặc thử 2D.");
        if (personError is not null) return personError;

        if (form.GarmentImage is null && string.IsNullOrWhiteSpace(form.GarmentImageUrl))
            return Failure(422, "missing_garment_image", "Vui lòng chọn ảnh trang phục để mặc thử.");
        if (form.GarmentImage is not null)
        {
            var garmentError = ValidateImage(form.GarmentImage, "Ảnh trang phục đang trống. Vui lòng chọn ảnh khác.");
            if (garmentError is not null) return garmentError;
        }

        var category = (form.Category ?? "auto").Trim().ToLowerInvariant();
        if (category is not ("auto" or "upper" or "lower" or "dress"))
            return Failure(422, "invalid_category", "Vui lòng chọn vùng trang phục hợp lệ.");
        if (form.GarmentImageUrl?.Length > 4096 || form.GarmentName?.Length > 500)
            return Failure(422, "invalid_garment_input", "Thông tin trang phục quá dài. Vui lòng chọn lại sản phẩm.");

        using var multipart = new MultipartFormDataContent();
        AddImage(multipart, form.PersonImage!, "person_image");
        if (form.GarmentImage is not null)
            AddImage(multipart, form.GarmentImage, "garment_image");
        else
        {
            var localGarment = AddLocalGarment(multipart, form.GarmentImageUrl!);
            if (localGarment.Error is not null) return localGarment.Error;
            if (!localGarment.IsLocal)
                multipart.Add(new StringContent(form.GarmentImageUrl!.Trim()), "garment_image_url");
        }
        multipart.Add(new StringContent(category), "category");
        if (!string.IsNullOrWhiteSpace(form.GarmentName))
            multipart.Add(new StringContent(form.GarmentName.Trim()), "garment_name");

        using var request = new HttpRequestMessage(HttpMethod.Post, "v1/try-on-2d/jobs") { Content = multipart };
        return await ProxyAsync(request, cancellationToken);
    }

    [HttpGet("{jobId}")]
    public Task<IActionResult> GetAsync(string jobId, CancellationToken cancellationToken) =>
        ForwardJobAsync(jobId, HttpMethod.Get, cancellationToken);

    [HttpDelete("{jobId}")]
    public Task<IActionResult> CancelAsync(string jobId, CancellationToken cancellationToken) =>
        ForwardJobAsync(jobId, HttpMethod.Delete, cancellationToken);

    private async Task<IActionResult> ForwardJobAsync(string jobId, HttpMethod method, CancellationToken cancellationToken)
    {
        if (!IsJobId(jobId))
            return Failure(422, "invalid_job_id", "Mã tác vụ mặc thử không hợp lệ.");
        using var request = new HttpRequestMessage(method, $"v1/try-on-2d/jobs/{jobId}");
        return await ProxyAsync(request, cancellationToken);
    }

    private async Task<IActionResult> ProxyAsync(HttpRequestMessage request, CancellationToken cancellationToken)
    {
        var configuredUrl = configuration["AiService:BaseUrl"] ?? "http://ai-service:8000";
        if (!Uri.TryCreate(configuredUrl.TrimEnd('/') + "/", UriKind.Absolute, out var baseUri) ||
            baseUri.Scheme is not ("http" or "https"))
            return Failure(503, "try_on_2d_not_configured", "Địa chỉ dịch vụ mặc thử chưa được cấu hình hợp lệ.");

        using var client = httpClientFactory.CreateClient();
        client.BaseAddress = baseUri;
        client.Timeout = TimeSpan.FromSeconds(30);
        try
        {
            using var response = await client.SendAsync(request, cancellationToken);
            await using var content = await response.Content.ReadAsStreamAsync(cancellationToken);
            using var document = await JsonDocument.ParseAsync(content, cancellationToken: cancellationToken);
            var body = document.RootElement;
            if (!response.IsSuccessStatusCode)
            {
                var detail = body.ValueKind == JsonValueKind.Object && body.TryGetProperty("detail", out var value) ? value : body;
                var code = ReadString(detail, "code") ?? "try_on_2d_job_failed";
                var message = ReadString(detail, "message") ??
                    (detail.ValueKind == JsonValueKind.String ? detail.GetString() : null) ??
                    "Không thể xử lý tác vụ mặc thử. Vui lòng thử lại.";
                return Failure((int)response.StatusCode, code, message);
            }

            var jobId = ReadString(body, "job_id");
            var state = ReadString(body, "status");
            if (jobId is null || !IsJobId(jobId) || state is null || !JobStates.Contains(state))
                return Failure(502, "invalid_ai_response", "Dịch vụ mặc thử trả về tiến độ không hợp lệ. Vui lòng thử lại.");

            return StatusCode((int)response.StatusCode, ApiResponse<JsonElement>.Ok(
                body.Clone(), ReadString(body, "message") ?? "Đã cập nhật tác vụ mặc thử."));
        }
        catch (OperationCanceledException) when (!cancellationToken.IsCancellationRequested)
        {
            logger.LogWarning("The local 2D try-on job API timed out.");
            return Failure(504, "try_on_2d_job_timeout", "Quá thời gian kết nối dịch vụ mặc thử. Vui lòng thử lại sau.");
        }
        catch (HttpRequestException exception)
        {
            logger.LogWarning(exception, "The local 2D try-on job API could not be reached.");
            return Failure(503, "try_on_2d_unavailable", "Chưa kết nối được dịch vụ mặc thử cục bộ. Vui lòng thử lại sau.");
        }
        catch (JsonException exception)
        {
            logger.LogWarning(exception, "The local 2D try-on job API returned invalid JSON.");
            return Failure(502, "invalid_ai_response", "Dịch vụ mặc thử trả về dữ liệu không hợp lệ. Vui lòng thử lại.");
        }
    }

    // Merchant uploads live on the API filesystem and cannot be fetched via localhost by FastAPI.
    private (bool IsLocal, IActionResult? Error) AddLocalGarment(MultipartFormDataContent form, string rawUrl)
    {
        var pathPart = rawUrl.Trim();
        if (!pathPart.StartsWith('/'))
        {
            if (!Uri.TryCreate(pathPart, UriKind.Absolute, out var uri) || uri.Scheme is not ("http" or "https"))
                return (false, null);
            var requestHost = HttpContext?.Request.Host.Host;
            if (!string.Equals(uri.Host, requestHost, StringComparison.OrdinalIgnoreCase) &&
                !string.Equals(uri.Host, "localhost", StringComparison.OrdinalIgnoreCase) &&
                !string.Equals(uri.Host, "127.0.0.1", StringComparison.OrdinalIgnoreCase))
                return (false, null);
            // Keep the original path until validation: Uri.AbsolutePath may normalize away '..'.
            var pathStart = pathPart.IndexOf('/', pathPart.IndexOf("://", StringComparison.Ordinal) + 3);
            pathPart = pathStart >= 0 ? pathPart[pathStart..] : "/";
        }

        var suffix = pathPart.IndexOfAny(['?', '#']);
        if (suffix >= 0) pathPart = pathPart[..suffix];
        pathPart = Uri.UnescapeDataString(pathPart).Replace('\\', '/');
        if (!pathPart.StartsWith("/uploads/", StringComparison.OrdinalIgnoreCase)) return (false, null);

        try
        {
            // Match the existing static-file provider and merchant upload storage.
            var uploadsRoot = Path.GetFullPath(Path.Combine(environment.ContentRootPath, "uploads"));
            var relative = pathPart["/uploads/".Length..].Replace('/', Path.DirectorySeparatorChar);
            var candidate = Path.GetFullPath(Path.Combine(uploadsRoot, relative));
            if (!candidate.StartsWith(uploadsRoot + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase))
                return (true, Failure(422, "invalid_garment_url", "Đường dẫn ảnh trang phục không hợp lệ."));
            if (!System.IO.File.Exists(candidate))
                return (true, Failure(404, "garment_image_not_found", "Ảnh sản phẩm không còn tồn tại. Vui lòng chọn ảnh khác."));
            var extension = Path.GetExtension(candidate);
            if (!ImageExtensions.Contains(extension))
                return (true, Failure(415, "unsupported_image_type", "Vui lòng chọn ảnh JPEG, PNG hoặc WebP."));
            var length = new FileInfo(candidate).Length;
            if (length == 0)
                return (true, Failure(422, "empty_image", "Ảnh trang phục đang trống. Vui lòng chọn ảnh khác."));
            if (length > MaxImageBytes)
                return (true, Failure(413, "image_too_large", "Mỗi ảnh mặc thử phải nhỏ hơn hoặc bằng 10 MiB."));
            var contentType = extension.ToLowerInvariant() switch
            {
                ".png" => "image/png",
                ".webp" => "image/webp",
                _ => "image/jpeg"
            };
            var content = new StreamContent(System.IO.File.OpenRead(candidate));
            content.Headers.ContentType = new MediaTypeHeaderValue(contentType);
            form.Add(content, "garment_image", Path.GetFileName(candidate));
            return (true, null);
        }
        catch (Exception exception) when (exception is ArgumentException or NotSupportedException or PathTooLongException)
        {
            return (true, Failure(422, "invalid_garment_url", "Đường dẫn ảnh trang phục không hợp lệ."));
        }
        catch (Exception exception) when (exception is IOException or UnauthorizedAccessException)
        {
            logger.LogWarning(exception, "A merchant garment upload could not be read for 2D try-on.");
            return (true, Failure(503, "garment_image_unavailable", "Chưa đọc được ảnh sản phẩm. Vui lòng chọn ảnh khác hoặc thử lại sau."));
        }
    }
    private IActionResult? ValidateImage(IFormFile? image, string missingMessage)
    {
        if (image is not { Length: > 0 }) return Failure(422, "empty_image", missingMessage);
        if (image.Length > MaxImageBytes) return Failure(413, "image_too_large", "Mỗi ảnh mặc thử phải nhỏ hơn hoặc bằng 10 MiB.");
        if (!ImageTypes.Contains(image.ContentType.Trim()) || !ImageExtensions.Contains(Path.GetExtension(image.FileName)))
            return Failure(415, "unsupported_image_type", "Vui lòng chọn ảnh JPEG, PNG hoặc WebP.");
        return null;
    }

    private static void AddImage(MultipartFormDataContent form, IFormFile image, string name)
    {
        var content = new StreamContent(image.OpenReadStream());
        content.Headers.ContentType = new MediaTypeHeaderValue(image.ContentType.Trim().ToLowerInvariant());
        form.Add(content, name, Path.GetFileName(image.FileName));
    }

    private IActionResult Failure(int status, string code, string message) =>
        StatusCode(status, ApiResponse<object?>.Failure(message, code));

    private static string? ReadString(JsonElement element, string name) =>
        element.ValueKind == JsonValueKind.Object && element.TryGetProperty(name, out var value) && value.ValueKind == JsonValueKind.String
            ? value.GetString() : null;

    private static bool IsJobId(string value) =>
        Regex.IsMatch(value, "^[a-f0-9]{32}$", RegexOptions.CultureInvariant, TimeSpan.FromMilliseconds(100));
}

