using FashionAI.Core.Common;

namespace FashionAI.API.Common;

public sealed class ApiResponseEndpointFilter : IEndpointFilter
{
    public async ValueTask<object?> InvokeAsync(EndpointFilterInvocationContext context, EndpointFilterDelegate next)
    {
        var result = await next(context);
        if (result is IValueHttpResult { Value: IApiResponse })
        {
            return result;
        }

        if (result is not IStatusCodeHttpResult statusCodeResult)
        {
            return result;
        }

        var statusCode = statusCodeResult.StatusCode ?? StatusCodes.Status500InternalServerError;
        if (statusCode is >= StatusCodes.Status200OK and < StatusCodes.Status300MultipleChoices)
        {
            var value = result is IValueHttpResult valueResult ? valueResult.Value : null;
            return Results.Json(ApiResponse<object?>.Ok(value), statusCode: statusCode == StatusCodes.Status204NoContent
                ? StatusCodes.Status200OK
                : statusCode);
        }

        var problemDetails = result.GetType().GetProperty("ProblemDetails")?.GetValue(result);
        var detail = problemDetails?.GetType().GetProperty("Detail")?.GetValue(problemDetails) as string;
        var message = string.IsNullOrWhiteSpace(detail) ? MessageFor(statusCode) : detail;

        return Results.Json(
            ApiResponse<object?>.Failure(message),
            statusCode: statusCode);
    }

    private static string MessageFor(int statusCode) => statusCode switch
    {
        StatusCodes.Status400BadRequest => "The request is invalid.",
        StatusCodes.Status401Unauthorized => "Authentication is required.",
        StatusCodes.Status403Forbidden => "You do not have permission to perform this action.",
        StatusCodes.Status404NotFound => "The requested resource was not found.",
        StatusCodes.Status409Conflict => "The request conflicts with the current resource state.",
        _ => "The request could not be completed."
    };
}
