using FashionAI.Core.DTOs;

namespace FashionAI.API.Middleware;

public sealed class ApiExceptionMiddleware(RequestDelegate next, ILogger<ApiExceptionMiddleware> logger)
{
    public async Task InvokeAsync(HttpContext context)
    {
        try
        {
            await next(context);
        }
        catch (FashionAI.Core.Catalog.CatalogException exception) when (!context.Response.HasStarted)
        {
            context.Response.Clear();
            context.Response.StatusCode = exception.StatusCode;
            await context.Response.WriteAsJsonAsync(new FashionAI.Core.Catalog.ApiResponse<object>(
                false, exception.Message, null, [exception.Message]));
        }
        catch (FashionAI.Core.DTOs.Vip.PaymentException exception) when (!context.Response.HasStarted)
        {
            context.Response.Clear();
            context.Response.StatusCode = exception.StatusCode;
            await context.Response.WriteAsJsonAsync(ApiResponse<object>.Fail(exception.Message));
        }
        catch (OperationCanceledException) when (context.RequestAborted.IsCancellationRequested)
        {
            // Client closed connection or cancelled request
            throw;
        }
        catch (BadHttpRequestException badHttp)
        {
            logger.LogWarning(badHttp, "Bad HTTP request for {Method} {Path}: {Message}", context.Request.Method, context.Request.Path, badHttp.Message);
            if (!context.Response.HasStarted)
            {
                context.Response.Clear();
                context.Response.StatusCode = badHttp.StatusCode;
                context.Response.ContentType = "application/json";
                await context.Response.WriteAsJsonAsync(ApiResponse<object>.Fail("Định dạng dữ liệu yêu cầu không hợp lệ."));
            }
        }
        catch (UnauthorizedAccessException unauthorized)
        {
            logger.LogWarning(unauthorized, "Unauthorized access attempt for {Method} {Path}.", context.Request.Method, context.Request.Path);
            if (!context.Response.HasStarted)
            {
                context.Response.Clear();
                context.Response.StatusCode = StatusCodes.Status403Forbidden;
                context.Response.ContentType = "application/json";
                await context.Response.WriteAsJsonAsync(ApiResponse<object>.Fail("Bạn không có quyền thực hiện thao tác này."));
            }
        }
        catch (KeyNotFoundException notFound)
        {
            logger.LogInformation(notFound, "Resource not found for {Method} {Path}.", context.Request.Method, context.Request.Path);
            if (!context.Response.HasStarted)
            {
                context.Response.Clear();
                context.Response.StatusCode = StatusCodes.Status404NotFound;
                context.Response.ContentType = "application/json";
                await context.Response.WriteAsJsonAsync(ApiResponse<object>.Fail("Không tìm thấy dữ liệu yêu cầu."));
            }
        }
        catch (Exception exception)
        {
            logger.LogError(exception, "Unhandled API exception for {Method} {Path}.", context.Request.Method, context.Request.Path);
            if (context.Response.HasStarted)
            {
                throw;
            }

            context.Response.Clear();
            context.Response.StatusCode = StatusCodes.Status500InternalServerError;
            context.Response.ContentType = "application/json";
            await context.Response.WriteAsJsonAsync(ApiResponse<object>.Fail("Đã xảy ra lỗi hệ thống. Vui lòng thử lại sau."));
        }
    }
}
