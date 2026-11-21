namespace FashionAI.Infrastructure.Services;

public sealed class SePayOptions
{
    public string BankCode { get; set; } = "";
    public string AccountNumber { get; set; } = "";
    public string AccountName { get; set; } = "";
    public string WebhookApiKey { get; set; } = "";
    public string Mode { get; set; } = "test";
    public string ApiToken { get; set; } = "";
}
