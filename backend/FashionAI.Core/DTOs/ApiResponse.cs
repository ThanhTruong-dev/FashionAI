namespace FashionAI.Core.DTOs;

public sealed class ApiResponse<T>
{
    public bool Success { get; init; }
    public string Message { get; init; } = string.Empty;
    public T? Data { get; init; }
    // Preserve account field-validation dictionaries and campaign error lists on the wire.
    public object? Errors { get; init; }

    public static ApiResponse<T> Ok(T? data, string message) => new()
    {
        Success = true,
        Message = message,
        Data = data
    };

    public static ApiResponse<T> Fail(string message, IReadOnlyDictionary<string, string[]>? errors = null) => new()
    {
        Success = false,
        Message = message,
        Errors = (object?)errors ?? new[] { message }
    };

    public static ApiResponse<T> Fail(string message, IEnumerable<string> errors) => new()
    {
        Success = false,
        Message = message,
        Errors = errors.ToList()
    };

    public static ApiResponse<T> Fail(string message, string error, params string[] additionalErrors) =>
        Fail(message, new[] { error }.Concat(additionalErrors));

}
