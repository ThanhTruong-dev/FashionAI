namespace FashionAI.Core.DTOs;

public sealed class DeleteAccountResponseDto
{
    public string Message { get; init; } = string.Empty;
    public bool IsDeletionRequested { get; init; }
    public DateTime? ScheduledDeletionAt { get; init; }
}
