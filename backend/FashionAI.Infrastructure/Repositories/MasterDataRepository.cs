using FashionAI.Core.DTOs;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Repositories;

public sealed class MasterDataRepository(AppDbContext dbContext) : IMasterDataRepository
{
    public async Task<IReadOnlyList<MasterDataDto>> GetAllAsync(CancellationToken cancellationToken)
    {
        var styles = await dbContext.Styles.AsNoTracking()
            .Select(style => new MasterDataDto
            {
                Id = style.Id,
                GroupType = "StyleTag",
                DisplayName = style.Name,
                Code = style.Code,
                Description = style.Description,
                DisplayOrder = style.DisplayOrder,
                IsActive = style.IsActive,
                CreatedAt = style.CreatedAt,
                UpdatedAt = style.UpdatedAt
            }).ToListAsync(cancellationToken);
        var occasions = await dbContext.Occasions.AsNoTracking()
            .Select(occasion => new MasterDataDto
            {
                Id = occasion.Id,
                GroupType = "Occasion",
                DisplayName = occasion.DisplayName,
                Code = occasion.Code,
                Description = occasion.Description,
                DisplayOrder = occasion.DisplayOrder,
                IsActive = occasion.IsActive,
                CreatedAt = occasion.CreatedAt,
                UpdatedAt = occasion.UpdatedAt
            }).ToListAsync(cancellationToken);
        var categories = await dbContext.ProductCategories.AsNoTracking()
            .Select(category => new MasterDataDto
            {
                Id = category.Id,
                GroupType = "ProductCategory",
                DisplayName = category.Name,
                Code = category.Code,
                Description = category.Description,
                DisplayOrder = category.DisplayOrder,
                IsActive = category.IsActive,
                CreatedAt = category.CreatedAt,
                UpdatedAt = category.UpdatedAt
            }).ToListAsync(cancellationToken);

        return styles.Concat(occasions).Concat(categories).ToArray();
    }

    public async Task<MasterDataDto?> FindAsync(string groupType, int id, CancellationToken cancellationToken) => groupType switch
    {
        "StyleTag" => await dbContext.Styles.AsNoTracking().Where(style => style.Id == id)
            .Select(style => new MasterDataDto
            {
                Id = style.Id, GroupType = "StyleTag", DisplayName = style.Name, Code = style.Code,
                Description = style.Description, DisplayOrder = style.DisplayOrder, IsActive = style.IsActive,
                CreatedAt = style.CreatedAt, UpdatedAt = style.UpdatedAt
            }).FirstOrDefaultAsync(cancellationToken),
        "Occasion" => await dbContext.Occasions.AsNoTracking().Where(occasion => occasion.Id == id)
            .Select(occasion => new MasterDataDto
            {
                Id = occasion.Id, GroupType = "Occasion", DisplayName = occasion.DisplayName, Code = occasion.Code,
                Description = occasion.Description, DisplayOrder = occasion.DisplayOrder, IsActive = occasion.IsActive,
                CreatedAt = occasion.CreatedAt, UpdatedAt = occasion.UpdatedAt
            }).FirstOrDefaultAsync(cancellationToken),
        "ProductCategory" => await dbContext.ProductCategories.AsNoTracking().Where(category => category.Id == id)
            .Select(category => new MasterDataDto
            {
                Id = category.Id, GroupType = "ProductCategory", DisplayName = category.Name, Code = category.Code,
                Description = category.Description, DisplayOrder = category.DisplayOrder, IsActive = category.IsActive,
                CreatedAt = category.CreatedAt, UpdatedAt = category.UpdatedAt
            }).FirstOrDefaultAsync(cancellationToken),
        _ => null
    };

    public async Task<MasterDataDto?> FindByCodeAsync(string groupType, string code, CancellationToken cancellationToken)
    {
        var id = groupType switch
        {
            "StyleTag" => await dbContext.Styles.AsNoTracking().Where(item => item.Code == code).Select(item => (int?)item.Id).FirstOrDefaultAsync(cancellationToken),
            "Occasion" => await dbContext.Occasions.AsNoTracking().Where(item => item.Code == code).Select(item => (int?)item.Id).FirstOrDefaultAsync(cancellationToken),
            "ProductCategory" => await dbContext.ProductCategories.AsNoTracking().Where(item => item.Code == code).Select(item => (int?)item.Id).FirstOrDefaultAsync(cancellationToken),
            _ => null
        };
        return id.HasValue ? await FindAsync(groupType, id.Value, cancellationToken) : null;
    }

    public Task<bool> CodeExistsAsync(string groupType, string code, int? exceptId, CancellationToken cancellationToken) => groupType switch
    {
        "StyleTag" => dbContext.Styles.AsNoTracking().AnyAsync(style => style.Code.ToLower() == code.ToLower() && (!exceptId.HasValue || style.Id != exceptId.Value), cancellationToken),
        "Occasion" => dbContext.Occasions.AsNoTracking().AnyAsync(occasion => occasion.Code.ToLower() == code.ToLower() && (!exceptId.HasValue || occasion.Id != exceptId.Value), cancellationToken),
        "ProductCategory" => dbContext.ProductCategories.AsNoTracking().AnyAsync(category => category.Code.ToLower() == code.ToLower() && (!exceptId.HasValue || category.Id != exceptId.Value), cancellationToken),
        _ => Task.FromResult(false)
    };

    public async Task<bool> IsOccasionCodeInUseAsync(string code, CancellationToken cancellationToken)
    {
        var profiles = await dbContext.FashionProfiles.AsNoTracking()
            .Where(profile => profile.Occasion != null)
            .Select(profile => profile.Occasion!)
            .ToListAsync(cancellationToken);
        return profiles.Any(value => value.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
            .Contains(code, StringComparer.OrdinalIgnoreCase));
    }

    public async Task<IReadOnlyList<MasterDataOptionDto>> GetActiveOptionsAsync(string groupType, CancellationToken cancellationToken) => groupType switch
    {
        "StyleTag" => await dbContext.Styles.AsNoTracking().Where(style => style.IsActive)
            .OrderBy(style => style.DisplayOrder).ThenBy(style => style.Name)
            .Select(style => new MasterDataOptionDto { Id = style.Id, GroupType = "StyleTag", DisplayName = style.Name, Code = style.Code, DisplayOrder = style.DisplayOrder })
            .ToListAsync(cancellationToken),
        "Occasion" => await dbContext.Occasions.AsNoTracking().Where(occasion => occasion.IsActive)
            .OrderBy(occasion => occasion.DisplayOrder).ThenBy(occasion => occasion.DisplayName)
            .Select(occasion => new MasterDataOptionDto { Id = occasion.Id, GroupType = "Occasion", DisplayName = occasion.DisplayName, Code = occasion.Code, DisplayOrder = occasion.DisplayOrder })
            .ToListAsync(cancellationToken),
        "ProductCategory" => await dbContext.ProductCategories.AsNoTracking().Where(category => category.IsActive)
            .OrderBy(category => category.DisplayOrder).ThenBy(category => category.Name)
            .Select(category => new MasterDataOptionDto { Id = category.Id, GroupType = "ProductCategory", DisplayName = category.Name, Code = category.Code, DisplayOrder = category.DisplayOrder })
            .ToListAsync(cancellationToken),
        _ => []
    };

    public async Task<MasterDataWriteResult> CreateAsync(CreateMasterDataDto request, string code, DateTime now, CancellationToken cancellationToken)
    {
        object entity = request.GroupType switch
        {
            "StyleTag" => new Style
            {
                Name = request.DisplayName.Trim(), Code = code, Description = CleanDescription(request.Description),
                DisplayOrder = request.DisplayOrder, IsActive = request.IsActive, CreatedAt = now, UpdatedAt = now
            },
            "Occasion" => new Occasion
            {
                DisplayName = request.DisplayName.Trim(), Code = code, Description = CleanDescription(request.Description),
                DisplayOrder = request.DisplayOrder, IsActive = request.IsActive, CreatedAt = now, UpdatedAt = now
            },
            "ProductCategory" => new ProductCategory
            {
                Name = request.DisplayName.Trim(), Code = code, Description = CleanDescription(request.Description),
                DisplayOrder = request.DisplayOrder, IsActive = request.IsActive, CreatedAt = now, UpdatedAt = now
            },
            _ => throw new ArgumentOutOfRangeException(nameof(request.GroupType))
        };

        switch (entity)
        {
            case Style style: dbContext.Styles.Add(style); break;
            case Occasion occasion: dbContext.Occasions.Add(occasion); break;
            case ProductCategory category: dbContext.ProductCategories.Add(category); break;
        }

        return await SaveWithDuplicateHandlingAsync(entity, cancellationToken);
    }

    public async Task<MasterDataWriteResult> UpdateAsync(string groupType, int id, UpdateMasterDataDto request, string code, DateTime now, CancellationToken cancellationToken)
    {
        object? entity = groupType switch
        {
            "StyleTag" => await dbContext.Styles.FirstOrDefaultAsync(style => style.Id == id, cancellationToken),
            "Occasion" => await dbContext.Occasions.FirstOrDefaultAsync(occasion => occasion.Id == id, cancellationToken),
            "ProductCategory" => await dbContext.ProductCategories.FirstOrDefaultAsync(category => category.Id == id, cancellationToken),
            _ => null
        };
        if (entity is null)
        {
            return MasterDataWriteResult.NotFound;
        }

        switch (entity)
        {
            case Style style:
                style.Name = request.DisplayName.Trim();
                style.Code = code;
                style.Description = CleanDescription(request.Description);
                style.DisplayOrder = request.DisplayOrder;
                style.IsActive = request.IsActive;
                style.UpdatedAt = now;
                break;
            case Occasion occasion:
                occasion.DisplayName = request.DisplayName.Trim();
                occasion.Code = code;
                occasion.Description = CleanDescription(request.Description);
                occasion.DisplayOrder = request.DisplayOrder;
                occasion.IsActive = request.IsActive;
                occasion.UpdatedAt = now;
                break;
            case ProductCategory category:
                category.Name = request.DisplayName.Trim();
                category.Code = code;
                category.Description = CleanDescription(request.Description);
                category.DisplayOrder = request.DisplayOrder;
                category.IsActive = request.IsActive;
                category.UpdatedAt = now;
                break;
        }

        return await SaveWithDuplicateHandlingAsync(entity, cancellationToken);
    }

    public async Task<MasterDataWriteResult> SetStatusAsync(string groupType, int id, bool isActive, DateTime now, CancellationToken cancellationToken)
    {
        object? entity = groupType switch
        {
            "StyleTag" => await dbContext.Styles.FirstOrDefaultAsync(style => style.Id == id, cancellationToken),
            "Occasion" => await dbContext.Occasions.FirstOrDefaultAsync(occasion => occasion.Id == id, cancellationToken),
            "ProductCategory" => await dbContext.ProductCategories.FirstOrDefaultAsync(category => category.Id == id, cancellationToken),
            _ => null
        };
        if (entity is null)
        {
            return MasterDataWriteResult.NotFound;
        }

        switch (entity)
        {
            case Style style: style.IsActive = isActive; style.UpdatedAt = now; break;
            case Occasion occasion: occasion.IsActive = isActive; occasion.UpdatedAt = now; break;
            case ProductCategory category: category.IsActive = isActive; category.UpdatedAt = now; break;
        }

        await dbContext.SaveChangesAsync(cancellationToken);
        return MasterDataWriteResult.Success;
    }

    private async Task<MasterDataWriteResult> SaveWithDuplicateHandlingAsync(object entity, CancellationToken cancellationToken)
    {
        try
        {
            await dbContext.SaveChangesAsync(cancellationToken);
            return MasterDataWriteResult.Success;
        }
        catch (DbUpdateException exception) when (exception.InnerException is SqlException sqlException && sqlException.Number is 2601 or 2627)
        {
            dbContext.Entry(entity).State = EntityState.Detached;
            return MasterDataWriteResult.Duplicate;
        }
    }

    private static string? CleanDescription(string? description) =>
        string.IsNullOrWhiteSpace(description) ? null : description.Trim();
}
