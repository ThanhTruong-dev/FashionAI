using FashionAI.Core.Common;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.Filters;

namespace FashionAI.API.Filters;

/// <summary>Applies the standard API response envelope to MVC results.</summary>
public sealed class ApiResponseActionFilter : IAsyncResultFilter
{
    public Task OnResultExecutionAsync(ResultExecutingContext context, ResultExecutionDelegate next)
    {
        // Never wrap FileResult, FileStreamResult, FileContentResult or VirtualFileResult
        if (context.Result is FileResult)
        {
            return next();
        }

        if (context.Result is ObjectResult { Value: { } value } objectResult && !IsAlreadyEnveloped(value))
        {
            // Do not wrap raw byte arrays or streams in ObjectResult
            if (value is byte[] or Stream)
            {
                return next();
            }

            var statusCode = objectResult.StatusCode ?? StatusCodes.Status200OK;
            var body = statusCode >= 400
                ? ApiResponse<object?>.Failure(ReadProblemDetail(value, statusCode))
                : ApiResponse<object?>.Ok(value);
            context.Result = new ObjectResult(body)
            {
                StatusCode = statusCode,
                DeclaredType = typeof(ApiResponse<object?>)
            };
        }
        else if (context.Result is ObjectResult { Value: null } nullResult)
        {
            context.Result = new ObjectResult(ApiResponse<object?>.Ok(null))
            {
                StatusCode = nullResult.StatusCode ?? StatusCodes.Status200OK,
                DeclaredType = typeof(ApiResponse<object?>)
            };
        }
        else if (context.Result is StatusCodeResult noContentResult && noContentResult.StatusCode == StatusCodes.Status204NoContent)
        {
            context.Result = new ObjectResult(ApiResponse<object?>.Ok(null))
            {
                StatusCode = StatusCodes.Status200OK,
                DeclaredType = typeof(ApiResponse<object?>)
            };
        }
        else if (context.Result is StatusCodeResult errorResult && errorResult.StatusCode is >= 400)
        {
            context.Result = new ObjectResult(ApiResponse<object?>.Failure(MessageFor(errorResult.StatusCode)))
            {
                StatusCode = errorResult.StatusCode,
                DeclaredType = typeof(ApiResponse<object?>)
            };
        }

        return next();
    }

    private static bool IsAlreadyEnveloped(object value) =>
        value is IApiResponse || value.GetType().Name.StartsWith("ApiResponse", StringComparison.Ordinal);

    private static string MessageFor(int statusCode) => statusCode switch
    {
        StatusCodes.Status400BadRequest => "The request is invalid.",
        StatusCodes.Status401Unauthorized => "Authentication is required.",
        StatusCodes.Status403Forbidden => "You do not have permission to perform this action.",
        StatusCodes.Status404NotFound => "The requested resource was not found.",
        StatusCodes.Status409Conflict => "The request conflicts with the current resource state.",
        StatusCodes.Status415UnsupportedMediaType => "The requested media type is not supported.",
        StatusCodes.Status422UnprocessableEntity => "The request entity could not be processed.",
        StatusCodes.Status429TooManyRequests => "Too many requests. Please try again later.",
        _ => "The request could not be completed."
    };

    private static string ReadProblemDetail(object value, int statusCode) =>
        value.GetType().GetProperty("Detail")?.GetValue(value) as string ?? MessageFor(statusCode);
}
