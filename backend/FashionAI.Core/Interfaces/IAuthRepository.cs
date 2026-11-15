using FashionAI.Core.Entities;

namespace FashionAI.Core.Interfaces;

public interface IAuthRepository
{
    Task<AuthUser?> FindByEmailAsync(string email, CancellationToken cancellationToken);
<<<<<<< Updated upstream
    Task<AuthUser?> FindByPublicIdAsync(Guid userId, CancellationToken cancellationToken);
=======
    Task<AuthUser?> FindByGoogleSubjectAsync(string googleSubject, CancellationToken cancellationToken);
    Task<bool> LinkGoogleSubjectAsync(string email, string googleSubject, CancellationToken cancellationToken);
    Task<AuthUser?> FindByFacebookSubjectAsync(string facebookSubject, CancellationToken cancellationToken);
>>>>>>> Stashed changes
    Task<bool> EmailExistsAsync(string email, CancellationToken cancellationToken);
    Task<bool> UsernameExistsAsync(string username, CancellationToken cancellationToken);
    Task<Role?> FindRoleByCodeAsync(string roleCode, CancellationToken cancellationToken);
    Task<bool> CreateAccountAsync(User user, UserProfile profile, int roleId, bool createMerchantProfile, CancellationToken cancellationToken);
}

public sealed record AuthUser(int Id, Guid PublicId, string Email, string PasswordHash, string Status, string FullName, string? AvatarUrl, string Role);
