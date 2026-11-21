using System.Text.Json.Serialization;
using FashionAI.Core.Contracts.Catalog;

namespace FashionAI.Core.Contracts.Recommendation;

public sealed record UserPreferences(
    [property: JsonPropertyName("product_types")] IReadOnlyList<string>? ProductTypes = null,
    [property: JsonPropertyName("colours")] IReadOnlyList<string>? Colours = null,
    [property: JsonPropertyName("patterns")] IReadOnlyList<string>? Patterns = null,
    [property: JsonPropertyName("keywords")] IReadOnlyList<string>? Keywords = null,
    [property: JsonPropertyName("styles")] IReadOnlyList<string>? Styles = null,
    [property: JsonPropertyName("occasions")] IReadOnlyList<string>? Occasions = null);

public sealed record ProductFilters(
    [property: JsonPropertyName("min_price")] decimal? MinPrice = null,
    [property: JsonPropertyName("max_price")] decimal? MaxPrice = null,
    [property: JsonPropertyName("categories")] IReadOnlyList<string>? Categories = null,
    [property: JsonPropertyName("sources")] IReadOnlyList<string>? Sources = null,
    [property: JsonPropertyName("exclude_product_keys")] IReadOnlyList<string>? ExcludeProductKeys = null);

public sealed record CatalogStatus(
    [property: JsonPropertyName("sql_server")] string SqlServer = "ok",
    [property: JsonPropertyName("external")] string External = "not_requested");

public sealed record AiRecommendationRequest(
    [property: JsonPropertyName("products")] IReadOnlyList<RecommendationProduct> Products,
    [property: JsonPropertyName("preferences")] UserPreferences Preferences,
    [property: JsonPropertyName("filters")] ProductFilters Filters,
    [property: JsonPropertyName("catalog_status")] CatalogStatus CatalogStatus,
    [property: JsonPropertyName("body_shape")] string BodyShape = "unknown",
    [property: JsonPropertyName("top_n")] int TopN = 3);

public sealed record ImageProcessingResponse(
    [property: JsonPropertyName("status")] string Status,
    [property: JsonPropertyName("rgb_invoked")] bool RgbInvoked,
    [property: JsonPropertyName("reasons")] IReadOnlyList<string> Reasons);

public sealed record BodyMeasurements(
    [property: JsonPropertyName("bust")] double? Bust = null,
    [property: JsonPropertyName("waist")] double? Waist = null,
    [property: JsonPropertyName("hip")] double? Hip = null);

public sealed record AnalysisResult(
    [property: JsonPropertyName("predicted_shape")] string PredictedShape,
    [property: JsonPropertyName("confidence")] double? Confidence,
    [property: JsonPropertyName("reliability_level")] string ReliabilityLevel,
    [property: JsonPropertyName("prediction_kind")] string PredictionKind,
    [property: JsonPropertyName("shape_verified")] bool ShapeVerified,
    [property: JsonPropertyName("confidence_is_accuracy")] bool ConfidenceIsAccuracy,
    [property: JsonPropertyName("image_processing")] ImageProcessingResponse? ImageProcessing = null,
    [property: JsonPropertyName("warnings")] IReadOnlyList<string>? Warnings = null,
    [property: JsonPropertyName("warning_codes")] IReadOnlyList<string>? WarningCodes = null,
    [property: JsonPropertyName("unknown_reasons")] IReadOnlyList<string>? UnknownReasons = null,
    [property: JsonPropertyName("reasons")] IReadOnlyList<string>? Reasons = null,
    [property: JsonPropertyName("analysis_method")] string? AnalysisMethod = null,
    [property: JsonPropertyName("measurement_ratios")] IReadOnlyDictionary<string, double>? MeasurementRatios = null);

public sealed record RankedProduct(
    [property: JsonPropertyName("product_id")] string ProductId,
    [property: JsonPropertyName("source")] string Source,
    [property: JsonPropertyName("marketplace")] string? Marketplace,
    [property: JsonPropertyName("name")] string Name,
    [property: JsonPropertyName("category")] string? Category,
    [property: JsonPropertyName("attributes")] ProductAttributes Attributes,
    [property: JsonPropertyName("price")] decimal? Price,
    [property: JsonPropertyName("currency")] string Currency,
    [property: JsonPropertyName("image_url")] string? ImageUrl,
    [property: JsonPropertyName("product_url")] string? ProductUrl,
    [property: JsonPropertyName("availability")] string Availability,
    [property: JsonPropertyName("merchant_id")] string? MerchantId,
    [property: JsonPropertyName("updated_at")] string? UpdatedAt,
    [property: JsonPropertyName("product_key")] string ProductKey,
    [property: JsonPropertyName("rank")] int Rank,
    [property: JsonPropertyName("score")] double Score,
    [property: JsonPropertyName("reason")] string Reason,
    [property: JsonPropertyName("score_breakdown")] IReadOnlyDictionary<string, double> ScoreBreakdown,
    [property: JsonPropertyName("is_hot_product")] bool IsHotProduct = false,
    [property: JsonPropertyName("sentiment_status")] string? SentimentStatus = null,
    [property: JsonPropertyName("hotness_score")] decimal? HotnessScore = null,
    [property: JsonPropertyName("campaign_id")] int? CampaignId = null,
    [property: JsonPropertyName("is_sponsored")] bool IsSponsored = false,
    [property: JsonPropertyName("boost_tier")] string? BoostTier = null);

public sealed record AiRecommendationResponse(
    [property: JsonPropertyName("api_version")] string ApiVersion,
    [property: JsonPropertyName("engine_version")] string EngineVersion,
    [property: JsonPropertyName("status")] string Status,
    [property: JsonPropertyName("requested_count")] int RequestedCount,
    [property: JsonPropertyName("returned_count")] int ReturnedCount,
    [property: JsonPropertyName("eligible_count")] int EligibleCount,
    [property: JsonPropertyName("warnings")] IReadOnlyList<string> Warnings,
    [property: JsonPropertyName("catalog_status")] CatalogStatus CatalogStatus,
    [property: JsonPropertyName("body_shape")] string BodyShape,
    [property: JsonPropertyName("body_shape_source")] string BodyShapeSource,
    [property: JsonPropertyName("shape_verified")] bool ShapeVerified,
    [property: JsonPropertyName("score_is_probability")] bool ScoreIsProbability,
    [property: JsonPropertyName("analysis")] AnalysisResult? Analysis,
    [property: JsonPropertyName("items")] IReadOnlyList<RankedProduct> Items);

public sealed record RecommendationQuery(
    [property: JsonPropertyName("preferences")] UserPreferences? Preferences = null,
    [property: JsonPropertyName("filters")] ProductFilters? Filters = null,
    [property: JsonPropertyName("source")] string Source = "all",
    [property: JsonPropertyName("marketplace")] string? Marketplace = null,
    [property: JsonPropertyName("body_shape")] string BodyShape = "unknown",
    [property: JsonPropertyName("limit")] int Limit = 1000,
    [property: JsonPropertyName("measurements")] BodyMeasurements? Measurements = null,
    [property: JsonPropertyName("top_n")] int TopN = 3);

public sealed record AiErrorDetail(
    [property: JsonPropertyName("code")] string Code,
    [property: JsonPropertyName("message")] string Message,
    [property: JsonPropertyName("errors")] IReadOnlyList<object>? Errors = null);

public sealed record AiErrorResponse(
    [property: JsonPropertyName("detail")] AiErrorDetail? Detail);

public sealed record AiTryOn2DStatusResponse(
    [property: JsonPropertyName("available")] bool Available,
    [property: JsonPropertyName("status")] string Status,
    [property: JsonPropertyName("model_id")] string ModelId,
    [property: JsonPropertyName("model_version")] string ModelVersion,
    [property: JsonPropertyName("training_mode")] string TrainingMode,
    [property: JsonPropertyName("trained_epochs")] int? TrainedEpochs,
    [property: JsonPropertyName("validation_metrics")] IReadOnlyDictionary<string, object?>? ValidationMetrics,
    [property: JsonPropertyName("supported_categories")] IReadOnlyList<string> SupportedCategories,
    [property: JsonPropertyName("device")] string Device,
    [property: JsonPropertyName("blockers")] IReadOnlyList<string> Blockers,
    [property: JsonPropertyName("warnings")] IReadOnlyList<string> Warnings);

public sealed record AiTryOn2DResponse(
    [property: JsonPropertyName("status")] string Status,
    [property: JsonPropertyName("model_id")] string ModelId,
    [property: JsonPropertyName("model_version")] string ModelVersion,
    [property: JsonPropertyName("training_mode")] string TrainingMode,
    [property: JsonPropertyName("category_used")] string CategoryUsed,
    [property: JsonPropertyName("garment_extraction_mode")] string GarmentExtractionMode,
    [property: JsonPropertyName("inference_ms")] int InferenceMs,
    [property: JsonPropertyName("image_width")] int ImageWidth,
    [property: JsonPropertyName("image_height")] int ImageHeight,
    [property: JsonPropertyName("result_image_base64")] string ResultImageBase64,
    [property: JsonPropertyName("warped_garment_base64")] string WarpedGarmentBase64,
    [property: JsonPropertyName("warnings")] IReadOnlyList<string> Warnings);

