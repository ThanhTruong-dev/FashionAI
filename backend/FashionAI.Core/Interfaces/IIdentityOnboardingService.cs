using FashionAI.Core.DTOs.Auth;
using FashionAI.Core.DTOs;

namespace FashionAI.Core.Interfaces;

public interface IGoogleIdentityVerifier
{
    Task<GoogleIdentity> VerifyAsync(string credential, CancellationToken cancellationToken);
}

public interface IIdentityOnboardingService
{
    Task<LoginResult> GoogleSignInAsync(GoogleSignInRequest request, LoginSessionContext session, CancellationToken cancellationToken);
    Task LinkGoogleAsync(Guid userId, GoogleSignInRequest request, CancellationToken cancellationToken);
    MerchantContractDto GetContract();
    Task<MerchantEnrollmentStatusDto> GetMerchantStatusAsync(Guid userId, CancellationToken cancellationToken);
    Task<LoginResult> EnrollMerchantAsync(Guid userId, MerchantEnrollmentRequest request, LoginSessionContext session, CancellationToken cancellationToken);
}
