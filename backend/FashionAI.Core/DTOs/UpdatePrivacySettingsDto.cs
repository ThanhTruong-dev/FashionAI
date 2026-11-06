namespace FashionAI.Core.DTOs;

public sealed class UpdatePrivacySettingsDto
{
    public bool IsProfilePublic { get; init; }
    public bool ReceiveWeeklyStyleEmails { get; init; }
}
