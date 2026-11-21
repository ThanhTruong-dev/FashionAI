using FashionAI.Core.Common;
using FashionAI.Core.Contracts.Catalog;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace FashionAI.API.Controllers.Shared;

[ApiController]
[AllowAnonymous]
[Route("v1/hm-images")]
[Route("api/v1/catalog/hm-images")]
public sealed class HmCatalogImagesController(
    IHmCatalogImageService service,
    ILogger<HmCatalogImagesController> logger) : ControllerBase
{
    [HttpGet("{articleId}.jpg")]
    public async Task<IActionResult> GetImage(string articleId, CancellationToken cancellationToken)
    {
        if (articleId.Length is < 6 or > 12 || articleId.Any(c => c is < '0' or > '9'))
        {
            return NotFound(ApiResponse<object?>.Failure("Không tìm thấy ảnh sản phẩm."));
        }

        try
        {
            var image = await service.GetImageAsync(articleId, cancellationToken);
            if (image is null)
            {
                return NotFound(ApiResponse<object?>.Failure("Không tìm thấy ảnh sản phẩm."));
            }

            Response.Headers.CacheControl = "public,max-age=300";
            Response.Headers.XContentTypeOptions = "nosniff";
            return File(image.Bytes, "image/jpeg");
        }
        catch (HmCatalogImageUnavailableException exception)
        {
            logger.LogWarning(exception, "The public H&M catalog image could not be read.");
            return StatusCode(StatusCodes.Status503ServiceUnavailable,
                ApiResponse<object?>.Failure("Ảnh sản phẩm hiện chưa tải được. Vui lòng thử lại sau."));
        }
    }
}
