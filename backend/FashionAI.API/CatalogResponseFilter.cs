using FashionAI.Core.Catalog;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.Filters;

namespace FashionAI.API;

public class CatalogResponseFilter : IResultFilter
{
    public void OnResultExecuting(ResultExecutingContext context)
    {
        if (context.Result is ObjectResult result)
        {
            if (result.Value?.GetType().IsGenericType == true && result.Value.GetType().GetGenericTypeDefinition() == typeof(ApiResponse<>)) return;
            var success = (result.StatusCode ?? 200) < 400;
            var message = "Yêu cầu không hợp lệ.";
            if (!success && result.Value is not null)
            {
                var json = System.Text.Json.JsonSerializer.SerializeToElement(result.Value);
                if (json.TryGetProperty("message", out var value)) message = value.GetString() ?? message;
            }
            result.Value = new ApiResponse<object>(success, success ? "Thành công." : message,
                success ? result.Value : null, success ? null : [System.Text.Json.JsonSerializer.Serialize(result.Value)]);
        }
        else if (context.Result is NotFoundResult)
            context.Result = new NotFoundObjectResult(new ApiResponse<object>(false, "Không tìm thấy danh mục.", null, ["Not found"]));
        else if (context.Result is NoContentResult)
            context.Result = new OkObjectResult(new ApiResponse<object>(true, "Đã xóa danh mục.", null));
    }
    public void OnResultExecuted(ResultExecutedContext context) { }
}
