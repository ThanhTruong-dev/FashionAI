using System.Text.Json;
using System.Text.Json.Serialization;

namespace FashionAI.Core.Contracts.SavedOutfits;

public class SavedOutfitItemDto
{
    [JsonPropertyName("product_id")]
    public int? ProductId { get; set; }

    [JsonPropertyName("external_product_id")]
    public int? ExternalProductId { get; set; }

    [JsonPropertyName("external_product_code")]
    public string? ExternalProductCode { get; set; }

    [JsonPropertyName("source")]
    public string Source { get; set; } = "sql_server";

    [JsonPropertyName("name")]
    public string Name { get; set; } = "";

    [JsonPropertyName("category")]
    public string? Category { get; set; }

    [JsonPropertyName("price")]
    public decimal? Price { get; set; }

    [JsonPropertyName("image_url")]
    public string? ImageUrl { get; set; }

    [JsonPropertyName("product_url")]
    public string? ProductUrl { get; set; }

    [JsonPropertyName("marketplace")]
    public string? Marketplace { get; set; }

    [JsonPropertyName("rank")]
    public int? Rank { get; set; }

    [JsonPropertyName("score")]
    public decimal? Score { get; set; }

    [JsonPropertyName("reason")]
    public string? Reason { get; set; }
}

public class SavedOutfitSnapshot
{
    [JsonPropertyName("name")]
    public string Name { get; set; } = "Bộ trang phục";

    [JsonPropertyName("notes")]
    public string? Notes { get; set; }

    [JsonPropertyName("items")]
    public List<SavedOutfitItemDto> Items { get; set; } = new();

    public static SavedOutfitSnapshot Parse(string? json, int outfitId)
    {
        if (string.IsNullOrWhiteSpace(json))
        {
            return new SavedOutfitSnapshot { Name = $"Bộ trang phục #{outfitId}" };
        }

        try
        {
            using var doc = JsonDocument.Parse(json);
            if (doc.RootElement.ValueKind == JsonValueKind.Array)
            {
                var items = JsonSerializer.Deserialize<List<SavedOutfitItemDto>>(json) ?? new();
                return new SavedOutfitSnapshot
                {
                    Name = $"Bộ trang phục #{outfitId}",
                    Items = items
                };
            }

            if (doc.RootElement.ValueKind == JsonValueKind.Object)
            {
                var snapshot = JsonSerializer.Deserialize<SavedOutfitSnapshot>(json);
                if (snapshot != null)
                {
                    if (string.IsNullOrWhiteSpace(snapshot.Name))
                    {
                        snapshot.Name = $"Bộ trang phục #{outfitId}";
                    }
                    return snapshot;
                }
            }
        }
        catch
        {
            // Fallback gracefully on unexpected JSON payload
        }

        return new SavedOutfitSnapshot { Name = $"Bộ trang phục #{outfitId}" };
    }
}

public class SaveOutfitRequest
{
    [JsonPropertyName("name")]
    public string? Name { get; set; }

    [JsonPropertyName("notes")]
    public string? Notes { get; set; }

    [JsonPropertyName("run_id")]
    public int? RunId { get; set; }

    [JsonPropertyName("recommendation_item_ids")]
    public List<int>? RecommendationItemIds { get; set; }

    [JsonPropertyName("items")]
    public List<SavedOutfitItemDto>? Items { get; set; }
}

public class RenameOutfitRequest
{
    [JsonPropertyName("name")]
    public string Name { get; set; } = "";
}

public class UpdateSavedOutfitRequest
{
    [JsonPropertyName("name")]
    public string? Name { get; set; }

    [JsonPropertyName("notes")]
    public string? Notes { get; set; }

    [JsonPropertyName("items")]
    public List<SavedOutfitItemDto>? Items { get; set; }
}

public class SavedOutfitSummaryDto
{
    [JsonPropertyName("id")]
    public int Id { get; set; }

    [JsonPropertyName("user_id")]
    public int UserId { get; set; }

    [JsonPropertyName("name")]
    public string Name { get; set; } = "";

    [JsonPropertyName("notes")]
    public string? Notes { get; set; }

    [JsonPropertyName("run_id")]
    public int? RunId { get; set; }

    [JsonPropertyName("item_count")]
    public int ItemCount { get; set; }

    [JsonPropertyName("preview_images")]
    public List<string> PreviewImages { get; set; } = new();

    [JsonPropertyName("created_at")]
    public DateTime CreatedAt { get; set; }
}

public class SavedOutfitDetailDto
{
    [JsonPropertyName("id")]
    public int Id { get; set; }

    [JsonPropertyName("user_id")]
    public int UserId { get; set; }

    [JsonPropertyName("name")]
    public string Name { get; set; } = "";

    [JsonPropertyName("notes")]
    public string? Notes { get; set; }

    [JsonPropertyName("run_id")]
    public int? RunId { get; set; }

    [JsonPropertyName("created_at")]
    public DateTime CreatedAt { get; set; }

    [JsonPropertyName("items")]
    public List<SavedOutfitItemDto> Items { get; set; } = new();
}

public class SavedOutfitPageResponse
{
    [JsonPropertyName("items")]
    public List<SavedOutfitSummaryDto> Items { get; set; } = new();

    [JsonPropertyName("page")]
    public int Page { get; set; }

    [JsonPropertyName("page_size")]
    public int PageSize { get; set; }

    [JsonPropertyName("total_count")]
    public int TotalCount { get; set; }

    [JsonPropertyName("total_pages")]
    public int TotalPages { get; set; }
}

