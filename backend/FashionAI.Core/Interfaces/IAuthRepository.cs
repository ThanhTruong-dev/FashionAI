using FashionAI.Core.Entities;

namespace FashionAI.Core.Interfaces;

public interface IAuthRepository
{
    Task<User?> FindByEmailAsync(string email, CancellationToken cancellationToken);
}
