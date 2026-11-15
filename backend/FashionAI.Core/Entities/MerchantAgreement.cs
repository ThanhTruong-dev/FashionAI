namespace FashionAI.Core.Entities;

public sealed class MerchantAgreement
{
    public int Id { get; set; }
    public int MerchantId { get; set; }
    public int UserId { get; set; }
    public string Version { get; set; } = "";
    public string LegalName { get; set; } = "";
    public string ContactPhone { get; set; } = "";
    public string ContractText { get; set; } = "";
    public string ContractSha256 { get; set; } = "";
    public DateTime AcceptedAt { get; set; }
    public string AcceptedIp { get; set; } = "";
    public Merchant Merchant { get; set; } = null!;
    public User User { get; set; } = null!;
}
