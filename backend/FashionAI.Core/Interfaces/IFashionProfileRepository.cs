using FashionAI.Core.Entities;

namespace FashionAI.Core.Interfaces;

public interface IFashionProfileRepository
{
    Task<User?> FindUserByPublicIdAsync(Guid publicUserId, CancellationToken cancellationToken);
    Task<FashionProfile?> FindByUserIdAsync(int userId, CancellationToken cancellationToken);
    Task<IReadOnlyList<Style>> GetActiveStylesByNamesAsync(IReadOnlyCollection<string> styleNames, CancellationToken cancellationToken);
    Task<IReadOnlyList<Occasion>> GetActiveOccasionsAsync(IReadOnlyCollection<string> occasions, CancellationToken cancellationToken);
    Task<FashionProfile> SaveAsync(FashionProfile profile, IReadOnlyCollection<Style> styles, CancellationToken cancellationToken);
}
