namespace FashionAI.Core.Common;

public interface IApiResponse;

public sealed record ApiResponse<T>(bool Success, string Message, T? Data, IReadOnlyList<string>? Errors) : IApiResponse
{
    public static ApiResponse<T> Ok(T data, string message = "Request completed successfully.") =>
        new(true, message, data, null);

    public static ApiResponse<T> Failure(string message, params string[] errors) =>
        new(false, message, default, errors.Length == 0 ? [message] : errors);
}
