namespace FashionAI.Core.DTOs.Admin;

public enum AdminManagementError
{
    None,
    NotFound,
    Conflict,
    Forbidden,
    Validation
}

public sealed record AdminManagementOperationResult<T>(
    T? Data,
    string? Error,
    AdminManagementError ErrorType = AdminManagementError.None)
{
    public bool IsSuccess => Data is not null;
}
