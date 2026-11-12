using System.Text.Json;
using FashionAI.Core.Contracts.Recommendation;
using FashionAI.Core.Entities;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Services;

public class SavedOutfitService : ISavedOutfitService
{
    private readonly AppDbContext _dbContext;
    private readonly ILogger<SavedOutfitService> _logger;

    public SavedOutfitService(AppDbContext dbContext, ILogger<SavedOutfitService> logger)
    {
        _dbContext = dbContext;
        _logger = logger;
    }

    public async Task<SavedOutfitDetailDto> SaveOutfitAsync(
        int userId,
        SaveOutfitRequest request,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(request);

        // 1. Verify recommendation run belongs to user if provided
        if (request.RunId.HasValue)
        {
            var run = await _dbContext.AiRecommendationRuns
                .Include(r => r.Request)
                .FirstOrDefaultAsync(r => r.Id == request.RunId.Value, cancellationToken);

            if (run == null || run.Request.UserId != userId)
            {
                throw new KeyNotFoundException($"Recommendation run {request.RunId.Value} not found or does not belong to the user.");
            }
        }

        // 2. Determine outfit items
        List<SavedOutfitItemDto> items;

        if (request.Items != null && request.Items.Count > 0)
        {
            items = request.Items;
        }
        else if (request.RunId.HasValue)
        {
            var itemsQuery = _dbContext.AiRecommendationItems.AsNoTracking()
                .Where(i => i.RunId == request.RunId.Value);

            if (request.RecommendationItemIds != null && request.RecommendationItemIds.Count > 0)
            {
                itemsQuery = itemsQuery.Where(i => request.RecommendationItemIds.Contains(i.Id));
            }

            var recommendationItems = await itemsQuery
                .OrderBy(i => i.Rank)
                .Select(i => new
                {
                    i.ProductId,
                    i.ExternalProductId,
                    i.ExternalProductCode,
                    i.Rank,
                    i.Score,
                    i.Reason,
                    i.ProductSnapshotJson,
                    InternalProduct = i.Product == null ? null : new
                    {
                        i.Product.Id,
                        i.Product.Name,
                        i.Product.Price,
                        i.Product.ExternalUrl,
                        Category = i.Product.Category == null ? null : i.Product.Category.Name,
                        ImageUrl = _dbContext.ProductImages.Where(img => img.ProductId == i.Product.Id)
                            .OrderBy(img => img.SortOrder).ThenBy(img => img.Id).Select(img => img.ImageUrl).FirstOrDefault()
                    },
                    ExternalProduct = i.ExternalProduct == null ? null : new
                    {
                        i.ExternalProduct.Id,
                        i.ExternalProduct.SourceProductCode,
                        i.ExternalProduct.Source,
                        i.ExternalProduct.Name,
                        i.ExternalProduct.Price,
                        i.ExternalProduct.ProductUrl,
                        i.ExternalProduct.ImageUrl,
                        Category = i.ExternalProduct.Category == null ? null : i.ExternalProduct.Category.Name
                    }
                })
                .ToListAsync(cancellationToken);

            items = new List<SavedOutfitItemDto>(recommendationItems.Count);
            foreach (var rec in recommendationItems)
            {
                if (rec.ProductSnapshotJson is { } json)
                {
                    var product = JsonSerializer.Deserialize<RankedProduct>(json)!;
                    items.Add(new SavedOutfitItemDto
                    {
                        Source = "csv", ExternalProductCode = product.ProductId, Name = product.Name,
                        Category = product.Category, Price = product.Price, ImageUrl = product.ImageUrl,
                        ProductUrl = null, Rank = rec.Rank, Score = rec.Score, Reason = rec.Reason
                    });
                }
                else if (rec.InternalProduct != null)
                {
                    items.Add(new SavedOutfitItemDto
                    {
                        ProductId = rec.InternalProduct.Id,
                        ExternalProductId = null,
                        ExternalProductCode = null,
                        Source = "sql_server",
                        Name = rec.InternalProduct.Name,
                        Category = rec.InternalProduct.Category,
                        Price = rec.InternalProduct.Price,
                        ImageUrl = rec.InternalProduct.ImageUrl,
                        ProductUrl = rec.InternalProduct.ExternalUrl,
                        Marketplace = null,
                        Rank = rec.Rank,
                        Score = rec.Score,
                        Reason = rec.Reason
                    });
                }
                else if (rec.ExternalProduct != null)
                {
                    items.Add(new SavedOutfitItemDto
                    {
                        ProductId = null,
                        ExternalProductId = rec.ExternalProduct.Id,
                        ExternalProductCode = rec.ExternalProduct.SourceProductCode,
                        Source = "external",
                        Name = rec.ExternalProduct.Name,
                        Category = rec.ExternalProduct.Category,
                        Price = rec.ExternalProduct.Price,
                        ImageUrl = rec.ExternalProduct.ImageUrl,
                        ProductUrl = rec.ExternalProduct.ProductUrl,
                        Marketplace = rec.ExternalProduct.Source,
                        Rank = rec.Rank,
                        Score = rec.Score,
                        Reason = rec.Reason
                    });
                }
                else
                {
                    items.Add(new SavedOutfitItemDto
                    {
                        ProductId = rec.ProductId,
                        ExternalProductId = rec.ExternalProductId,
                        ExternalProductCode = rec.ExternalProductCode,
                        Source = rec.ProductId != null ? "sql_server" : "external",
                        Rank = rec.Rank,
                        Score = rec.Score,
                        Reason = rec.Reason
                    });
                }
            }
        }
        else
        {
            throw new ArgumentException("Either items or run_id must be provided to create a saved outfit.");
        }

        if (items.Count == 0)
        {
            throw new ArgumentException("An outfit must contain at least one item.");
        }

        // 3. Formulate snapshot conforming to ISJSON([items_snapshot_json]) = 1
        var outfitName = !string.IsNullOrWhiteSpace(request.Name)
            ? request.Name.Trim()
            : $"Bộ trang phục {DateTime.UtcNow:dd/MM/yyyy HH:mm}";

        var snapshot = new SavedOutfitSnapshot
        {
            Name = outfitName,
            Notes = request.Notes?.Trim(),
            Items = items
        };

        var snapshotJson = JsonSerializer.Serialize(snapshot);

        // 4. Save entity to database
        var outfit = new SavedOutfit
        {
            UserId = userId,
            RunId = request.RunId,
            ItemsSnapshotJson = snapshotJson,
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.SavedOutfits.Add(outfit);
        await _dbContext.SaveChangesAsync(cancellationToken);

        _logger.LogInformation("Saved outfit {OutfitId} for user {UserId} with {Count} items.", outfit.Id, userId, items.Count);

        return new SavedOutfitDetailDto
        {
            Id = outfit.Id,
            UserId = outfit.UserId,
            Name = snapshot.Name,
            Notes = snapshot.Notes,
            RunId = outfit.RunId,
            CreatedAt = outfit.CreatedAt,
            Items = snapshot.Items
        };
    }

    public async Task<SavedOutfitPageResponse> GetUserOutfitsAsync(
        int userId,
        int page = 1,
        int pageSize = 20,
        CancellationToken cancellationToken = default)
    {
        if (page < 1) page = 1;
        if (pageSize is < 1 or > 100) pageSize = 20;

        var query = _dbContext.SavedOutfits
            .AsNoTracking()
            .Where(o => o.UserId == userId);

        var totalCount = await query.CountAsync(cancellationToken);

        var outfits = await query
            .OrderByDescending(o => o.CreatedAt)
            .Skip((page - 1) * pageSize)
            .Take(pageSize)
            .ToListAsync(cancellationToken);

        var items = outfits.Select(o =>
        {
            var snapshot = SavedOutfitSnapshot.Parse(o.ItemsSnapshotJson, o.Id);
            var previewImages = snapshot.Items
                .Where(i => !string.IsNullOrWhiteSpace(i.ImageUrl))
                .Select(i => i.ImageUrl!)
                .Take(4)
                .ToList();

            return new SavedOutfitSummaryDto
            {
                Id = o.Id,
                UserId = o.UserId,
                Name = snapshot.Name,
                Notes = snapshot.Notes,
                RunId = o.RunId,
                ItemCount = snapshot.Items.Count,
                PreviewImages = previewImages,
                CreatedAt = o.CreatedAt
            };
        }).ToList();

        return new SavedOutfitPageResponse
        {
            Items = items,
            Page = page,
            PageSize = pageSize,
            TotalCount = totalCount,
            TotalPages = (int)Math.Ceiling((double)totalCount / pageSize)
        };
    }

    public async Task<SavedOutfitDetailDto?> GetOutfitDetailAsync(
        int userId,
        int outfitId,
        CancellationToken cancellationToken = default)
    {
        var outfit = await _dbContext.SavedOutfits
            .AsNoTracking()
            .FirstOrDefaultAsync(o => o.Id == outfitId && o.UserId == userId, cancellationToken);

        if (outfit == null) return null;

        var snapshot = SavedOutfitSnapshot.Parse(outfit.ItemsSnapshotJson, outfit.Id);

        return new SavedOutfitDetailDto
        {
            Id = outfit.Id,
            UserId = outfit.UserId,
            Name = snapshot.Name,
            Notes = snapshot.Notes,
            RunId = outfit.RunId,
            CreatedAt = outfit.CreatedAt,
            Items = snapshot.Items
        };
    }

    public async Task<SavedOutfitDetailDto?> RenameOutfitAsync(
        int userId,
        int outfitId,
        string newName,
        CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(newName))
        {
            throw new ArgumentException("Outfit name cannot be empty.", nameof(newName));
        }

        var outfit = await _dbContext.SavedOutfits
            .FirstOrDefaultAsync(o => o.Id == outfitId && o.UserId == userId, cancellationToken);

        if (outfit == null) return null;

        var snapshot = SavedOutfitSnapshot.Parse(outfit.ItemsSnapshotJson, outfit.Id);
        snapshot.Name = newName.Trim();

        outfit.ItemsSnapshotJson = JsonSerializer.Serialize(snapshot);
        await _dbContext.SaveChangesAsync(cancellationToken);

        _logger.LogInformation("Renamed outfit {OutfitId} to '{Name}' for user {UserId}.", outfitId, snapshot.Name, userId);

        return new SavedOutfitDetailDto
        {
            Id = outfit.Id,
            UserId = outfit.UserId,
            Name = snapshot.Name,
            Notes = snapshot.Notes,
            RunId = outfit.RunId,
            CreatedAt = outfit.CreatedAt,
            Items = snapshot.Items
        };
    }

    public async Task<SavedOutfitDetailDto?> UpdateOutfitAsync(
        int userId,
        int outfitId,
        UpdateSavedOutfitRequest request,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(request);

        var outfit = await _dbContext.SavedOutfits
            .FirstOrDefaultAsync(o => o.Id == outfitId && o.UserId == userId, cancellationToken);

        if (outfit == null) return null;

        var snapshot = SavedOutfitSnapshot.Parse(outfit.ItemsSnapshotJson, outfit.Id);

        if (!string.IsNullOrWhiteSpace(request.Name))
        {
            snapshot.Name = request.Name.Trim();
        }

        if (request.Notes != null)
        {
            snapshot.Notes = request.Notes.Trim();
        }

        if (request.Items != null && request.Items.Count > 0)
        {
            snapshot.Items = request.Items;
        }

        outfit.ItemsSnapshotJson = JsonSerializer.Serialize(snapshot);
        await _dbContext.SaveChangesAsync(cancellationToken);

        _logger.LogInformation("Updated outfit {OutfitId} for user {UserId}.", outfitId, userId);

        return new SavedOutfitDetailDto
        {
            Id = outfit.Id,
            UserId = outfit.UserId,
            Name = snapshot.Name,
            Notes = snapshot.Notes,
            RunId = outfit.RunId,
            CreatedAt = outfit.CreatedAt,
            Items = snapshot.Items
        };
    }

    public async Task<bool> DeleteOutfitAsync(
        int userId,
        int outfitId,
        CancellationToken cancellationToken = default)
    {
        var outfit = await _dbContext.SavedOutfits
            .FirstOrDefaultAsync(o => o.Id == outfitId && o.UserId == userId, cancellationToken);

        if (outfit == null) return false;

        _dbContext.SavedOutfits.Remove(outfit);
        await _dbContext.SaveChangesAsync(cancellationToken);

        _logger.LogInformation("Deleted saved outfit {OutfitId} for user {UserId}.", outfitId, userId);
        return true;
    }
}
