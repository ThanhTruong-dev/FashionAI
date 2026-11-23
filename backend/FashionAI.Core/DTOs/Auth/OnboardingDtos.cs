using System.ComponentModel.DataAnnotations;

namespace FashionAI.Core.DTOs.Auth;

public sealed class GoogleSignInRequest
{
    [Required, StringLength(10000)] public string Credential { get; init; } = "";
    public bool AcceptTerms { get; init; }
}

public sealed class MerchantEnrollmentRequest
{
    [Required, StringLength(200, MinimumLength = 2)] public string ShopName { get; init; } = "";
    [Required, StringLength(150, MinimumLength = 2)] public string LegalName { get; init; } = "";
    [Required, Phone, StringLength(30)] public string ContactPhone { get; init; } = "";
    [Required, StringLength(40)] public string ContractVersion { get; init; } = "";
    public bool AcceptContract { get; init; }
}

public sealed record GoogleIdentity(string Subject, string Email, string Name, string? Picture);
public sealed record MerchantContractDto(string Version, string Title, string Content);
public sealed record MerchantEnrollmentStatusDto(
    bool IsMerchant,
    string? ShopName,
    string? ContractVersion,
    DateTime? AcceptedAt,
    string? MerchantStatus = null);
public sealed class OnboardingException(int statusCode, string message) : Exception(message)
{
    public int StatusCode { get; } = statusCode;
}
