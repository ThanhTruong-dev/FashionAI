using System.Data.Common;
using System.Text.Json;
using FashionAI.Core.Contracts.Recommendation;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace FashionAI.Infrastructure.Services;

public sealed class RecommendationExclusionService(
    AppDbContext db,
    ILogger<RecommendationExclusionService> logger) : IRecommendationExclusionService
{
    public async Task<ProductFilters?> MergeDislikedExclusionsAsync(
        int userId,
        ProductFilters? filters,
        CancellationToken cancellationToken = default)
    {
        try
        {
            var ratings = await db.AiFeedback
                .AsNoTracking()
                .Where(f => f.UserId == userId && f.ItemId != null)
                .OrderByDescending(f => f.UpdatedAt)
                .ThenByDescending(f => f.Id)
                .Select(f => new
                {
                    f.Rating,
                    f.Item!.ProductId,
                    f.Item.ExternalProductCode,
                    f.Item.ProductSnapshotJson,
                    Marketplace = f.Item.ExternalProduct == null ? null : f.Item.ExternalProduct.Source
                })
                .ToListAsync(cancellationToken);

            var dislikedKeys = ratings
                .GroupBy(f => f.ProductId.HasValue
                    ? $"sql_server:{f.ProductId}"
                    : f.ProductSnapshotJson != null
                        ? $"csv:{f.ExternalProductCode}"
                        : $"external:{f.Marketplace}:{f.ExternalProductCode}")
                .Where(g => !string.IsNullOrWhiteSpace(g.Key) && g.First().Rating <= 2)
                .Select(g => g.Key)
                .ToList();

            return MergeExclusionKeys(filters, dislikedKeys);
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException or DbException or InvalidOperationException)
        {
            logger.LogWarning(
                ex,
                "Skipping disliked-product pre-filtering due to SQL Server error for user {UserId}: {Message}",
                userId,
                ex.Message);
            return filters;
        }
    }

    public async Task<(ProductFilters? Filters, IReadOnlyList<string> ProductKeys)> MergeRecentRecommendationExclusionsAsync(
        int userId,
        UserPreferences? preferences,
        ProductFilters? filters,
        string? bodyShape,
        CancellationToken cancellationToken = default)
    {
        try
        {
            const int recentRunSearchWindow = 12;
            const int matchingRunsToRotate = 2;
            var recentRuns = await db.AiRecommendationRuns
                .AsNoTracking()
                .Where(run => run.Request.UserId == userId && run.Request.Status == "completed")
                .OrderByDescending(run => run.CreatedAt)
                .ThenByDescending(run => run.Id)
                .Select(run => new { run.Id, run.PreferencesJson })
                .Take(recentRunSearchWindow)
                .ToListAsync(cancellationToken);

            var recentRunIds = recentRuns
                .Where(run => HasSameRecommendationCriteria(run.PreferencesJson, preferences, filters, bodyShape))
                .Take(matchingRunsToRotate)
                .Select(run => run.Id)
                .ToArray();

            if (recentRunIds.Length == 0)
            {
                return (filters, Array.Empty<string>());
            }

            var items = await db.AiRecommendationItems
                .AsNoTracking()
                .Where(item => recentRunIds.Contains(item.RunId))
                .Select(item => new
                {
                    item.ProductId,
                    item.ExternalProductCode,
                    IsCsv = item.ProductSnapshotJson != null,
                    Marketplace = item.ExternalProduct == null ? null : item.ExternalProduct.Source
                })
                .ToListAsync(cancellationToken);

            var recentKeys = items
                .Select(item => item.ProductId.HasValue
                    ? $"sql_server:{item.ProductId.Value}"
                    : string.IsNullOrWhiteSpace(item.ExternalProductCode)
                        ? null
                        : item.IsCsv
                            ? $"csv:{item.ExternalProductCode}"
                            : string.IsNullOrWhiteSpace(item.Marketplace)
                                ? null
                                : $"external:{item.Marketplace.Trim().ToLowerInvariant()}:{item.ExternalProductCode}")
                .Where(key => !string.IsNullOrWhiteSpace(key))
                .Cast<string>()
                .Distinct(StringComparer.Ordinal)
                .ToArray();

            if (recentKeys.Length == 0)
            {
                return (filters, Array.Empty<string>());
            }

            return (MergeExclusionKeys(filters, recentKeys), recentKeys);
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException or DbException or InvalidOperationException)
        {
            logger.LogWarning(
                ex,
                "Skipping recent-product rotation due to SQL Server error for user {UserId}: {Message}",
                userId,
                ex.Message);
            return (filters, Array.Empty<string>());
        }
    }

    private static ProductFilters? MergeExclusionKeys(ProductFilters? filters, IReadOnlyList<string> additionalKeys)
    {
        if (additionalKeys.Count == 0)
        {
            return filters;
        }

        var merged = new List<string>();
        var seen = new HashSet<string>(StringComparer.Ordinal);
        if (filters?.ExcludeProductKeys is { Count: > 0 })
        {
            foreach (var existing in filters.ExcludeProductKeys)
            {
                if (!string.IsNullOrWhiteSpace(existing) && seen.Add(existing))
                {
                    merged.Add(existing);
                }
            }
        }

        foreach (var key in additionalKeys)
        {
            if (!string.IsNullOrWhiteSpace(key) && seen.Add(key))
            {
                merged.Add(key);
            }
        }

        return (filters ?? new ProductFilters()) with { ExcludeProductKeys = merged };
    }

    private static bool HasSameRecommendationCriteria(
        string preferencesJson,
        UserPreferences? preferences,
        ProductFilters? filters,
        string? bodyShape)
    {
        try
        {
            using var document = JsonDocument.Parse(preferencesJson);
            if (!document.RootElement.TryGetProperty("preferences", out var savedPreferencesElement) ||
                !document.RootElement.TryGetProperty("filters", out var savedFiltersElement))
            {
                return false;
            }

            var savedPreferences = JsonSerializer.Deserialize<UserPreferences>(savedPreferencesElement.GetRawText()) ?? new UserPreferences();
            var savedFilters = JsonSerializer.Deserialize<ProductFilters>(savedFiltersElement.GetRawText()) ?? new ProductFilters();
            var currentPreferences = preferences ?? new UserPreferences();
            var currentFilters = filters ?? new ProductFilters();
            var savedBodyShape = document.RootElement.TryGetProperty("body_shape", out var savedBodyShapeElement)
                ? savedBodyShapeElement.GetString()
                : null;

            return SameValues(savedPreferences.ProductTypes, currentPreferences.ProductTypes) &&
                   SameValues(savedPreferences.Colours, currentPreferences.Colours) &&
                   SameValues(savedPreferences.Patterns, currentPreferences.Patterns) &&
                   SameValues(savedPreferences.Keywords, currentPreferences.Keywords) &&
                   SameValues(savedPreferences.Styles, currentPreferences.Styles) &&
                   SameValues(savedPreferences.Occasions, currentPreferences.Occasions) &&
                   savedFilters.MinPrice == currentFilters.MinPrice &&
                   savedFilters.MaxPrice == currentFilters.MaxPrice &&
                   SameValues(savedFilters.Categories, currentFilters.Categories) &&
                   SameValues(savedFilters.Sources, currentFilters.Sources) &&
                   (string.IsNullOrWhiteSpace(bodyShape) || bodyShape == "unknown" ||
                    string.Equals(savedBodyShape, bodyShape, StringComparison.OrdinalIgnoreCase));
        }
        catch (JsonException)
        {
            return false;
        }
    }

    private static bool SameValues(IReadOnlyList<string>? left, IReadOnlyList<string>? right)
    {
        var normalizedLeft = (left ?? Array.Empty<string>())
            .Where(value => !string.IsNullOrWhiteSpace(value))
            .Select(value => value.Trim())
            .OrderBy(value => value, StringComparer.OrdinalIgnoreCase)
            .ToArray();
        var normalizedRight = (right ?? Array.Empty<string>())
            .Where(value => !string.IsNullOrWhiteSpace(value))
            .Select(value => value.Trim())
            .OrderBy(value => value, StringComparer.OrdinalIgnoreCase)
            .ToArray();
        return normalizedLeft.SequenceEqual(normalizedRight, StringComparer.OrdinalIgnoreCase);
    }
}
