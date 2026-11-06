using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Repositories;

public sealed class FashionProfileRepository(AppDbContext dbContext) : IFashionProfileRepository
{
    public Task<User?> FindUserByPublicIdAsync(Guid publicUserId, CancellationToken cancellationToken) =>
        dbContext.Users.AsNoTracking().FirstOrDefaultAsync(user => user.PublicId == publicUserId, cancellationToken);

    public Task<FashionProfile?> FindByUserIdAsync(int userId, CancellationToken cancellationToken) =>
        dbContext.FashionProfiles
            .Include(profile => profile.Styles)
            .ThenInclude(link => link.Style)
            .FirstOrDefaultAsync(profile => profile.UserId == userId, cancellationToken);

    public async Task<IReadOnlyList<Style>> GetActiveStylesByNamesAsync(IReadOnlyCollection<string> styleNames, CancellationToken cancellationToken)
    {
        if (styleNames.Count == 0)
        {
            return [];
        }

        var normalizedNames = styleNames.Select(name => name.ToLower()).ToArray();
        return await dbContext.Styles
            .Where(style => style.IsActive && (normalizedNames.Contains(style.Name.ToLower()) || normalizedNames.Contains(style.Code.ToLower())))
            .ToListAsync(cancellationToken);
    }

    public async Task<IReadOnlyList<Occasion>> GetActiveOccasionsAsync(IReadOnlyCollection<string> occasions, CancellationToken cancellationToken)
    {
        if (occasions.Count == 0)
        {
            return [];
        }

        var normalizedValues = occasions.Select(value => value.ToLower()).ToArray();
        return await dbContext.Occasions
            .Where(occasion => occasion.IsActive &&
                (normalizedValues.Contains(occasion.Code.ToLower()) || normalizedValues.Contains(occasion.DisplayName.ToLower())))
            .ToListAsync(cancellationToken);
    }

    public async Task<FashionProfile> SaveAsync(FashionProfile profile, IReadOnlyCollection<Style> styles, CancellationToken cancellationToken)
    {
        await using var transaction = await dbContext.Database.BeginTransactionAsync(cancellationToken);
        if (profile.Id == 0)
        {
            dbContext.FashionProfiles.Add(profile);
            await dbContext.SaveChangesAsync(cancellationToken);
        }

        var selectedStyleIds = styles.Select(style => style.Id).ToHashSet();
        var removedLinks = profile.Styles.Where(link => !selectedStyleIds.Contains(link.StyleId)).ToArray();
        dbContext.FashionProfileStyles.RemoveRange(removedLinks);
        foreach (var link in removedLinks)
        {
            profile.Styles.Remove(link);
        }

        var existingStyleIds = profile.Styles.Select(link => link.StyleId).ToHashSet();
        foreach (var style in styles.Where(style => !existingStyleIds.Contains(style.Id)))
        {
            var link = new FashionProfileStyle
            {
                FashionProfileId = profile.Id,
                StyleId = style.Id,
                FashionProfile = profile,
                Style = style
            };
            profile.Styles.Add(link);
        }

        await dbContext.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return profile;
    }
}
