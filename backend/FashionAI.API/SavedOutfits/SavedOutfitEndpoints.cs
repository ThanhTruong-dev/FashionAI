using FashionAI.API.History;
using Microsoft.Data.SqlClient;
using FashionAI.API.Common;

namespace FashionAI.API.SavedOutfits;

public static class SavedOutfitEndpoints
{
    public static IEndpointRouteBuilder MapSavedOutfits(this IEndpointRouteBuilder endpoints)
    {
        var group = endpoints.MapGroup("/api/v1/saved-outfits");
        group.AddEndpointFilter<ApiResponseEndpointFilter>();

        group.MapPost("/", CreateOutfitAsync)
            .WithName("CreateSavedOutfit")
            .WithSummary("Save a favorite outfit from AI recommendation or custom product selection.")
            .WithDescription("Requires authenticated user identity. Stored in saved_outfits table.");

        group.MapGet("/", GetOutfitsAsync)
            .WithName("GetUserSavedOutfits")
            .WithSummary("Get authenticated user's list of saved outfits with pagination.")
            .WithDescription("Requires authenticated user identity. Users can only access their own outfits.");

        group.MapGet("/{id:int}", GetOutfitDetailAsync)
            .WithName("GetSavedOutfitDetail")
            .WithSummary("Get full detail and product items of a saved outfit.")
            .WithDescription("Requires authenticated user identity. Returns 404 if not found or unauthorized.");

        group.MapPatch("/{id:int}", UpdateOutfitAsync)
            .WithName("UpdateSavedOutfitPartial")
            .WithSummary("Partially update a saved outfit name, notes, or items.")
            .WithDescription("Requires authenticated user identity.");

        group.MapPatch("/{id:int}/rename", RenameOutfitAsync)
            .WithName("RenameSavedOutfitExplicit")
            .WithSummary("Explicit endpoint to rename a saved outfit.")
            .WithDescription("Requires authenticated user identity.");

        group.MapPut("/{id:int}", UpdateOutfitAsync)
            .WithName("UpdateSavedOutfit")
            .WithSummary("Update details or items of a saved outfit.")
            .WithDescription("Requires authenticated user identity.");

        group.MapDelete("/{id:int}", DeleteOutfitAsync)
            .WithName("DeleteSavedOutfit")
            .WithSummary("Delete a saved outfit.")
            .WithDescription("Requires authenticated user identity. Returns 404 if not found or unauthorized.");

        // Alias /api/v1/recommendations/outfits
        var recGroup = endpoints.MapGroup("/api/v1/recommendations/outfits");
        recGroup.AddEndpointFilter<ApiResponseEndpointFilter>();
        recGroup.MapPost("/", CreateOutfitAsync).WithName("RecCreateSavedOutfit");
        recGroup.MapGet("/", GetOutfitsAsync).WithName("RecGetUserSavedOutfits");
        recGroup.MapGet("/{id:int}", GetOutfitDetailAsync).WithName("RecGetSavedOutfitDetail");
        recGroup.MapPatch("/{id:int}", UpdateOutfitAsync).WithName("RecUpdateSavedOutfitPartial");
        recGroup.MapPatch("/{id:int}/rename", RenameOutfitAsync).WithName("RecRenameSavedOutfitExplicit");
        recGroup.MapPut("/{id:int}", UpdateOutfitAsync).WithName("RecUpdateSavedOutfit");
        recGroup.MapDelete("/{id:int}", DeleteOutfitAsync).WithName("RecDeleteSavedOutfit");

        return endpoints;
    }

    private static async Task<IResult> CreateOutfitAsync(
        SaveOutfitRequest request,
        HttpContext httpContext,
        ISavedOutfitService outfitService,
        ILogger<SavedOutfitService> logger,
        CancellationToken cancellationToken)
    {
        var userId = AiHistoryEndpoints.GetAuthenticatedUserId(httpContext);
        if (userId is null)
        {
            return TypedResults.Unauthorized();
        }

        try
        {
            var result = await outfitService.SaveOutfitAsync(userId.Value, request, cancellationToken);
            return TypedResults.Created($"/api/v1/saved-outfits/{result.Id}", result);
        }
        catch (ArgumentException ex)
        {
            return TypedResults.Problem(
                statusCode: StatusCodes.Status400BadRequest,
                title: "invalid_outfit_data",
                detail: ex.Message);
        }
        catch (KeyNotFoundException ex)
        {
            return TypedResults.NotFound(new { message = ex.Message });
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        {
            logger.LogError(ex, "Database failure while saving outfit for user {UserId}.", userId);
            return TypedResults.Problem(
                statusCode: StatusCodes.Status503ServiceUnavailable,
                title: "outfit_storage_unavailable",
                detail: "Unable to save outfit to database. Please try again later.");
        }
    }

    private static async Task<IResult> GetOutfitsAsync(
        HttpContext httpContext,
        ISavedOutfitService outfitService,
        ILogger<SavedOutfitService> logger,
        CancellationToken cancellationToken,
        int page = 1,
        int page_size = 20)
    {
        var userId = AiHistoryEndpoints.GetAuthenticatedUserId(httpContext);
        if (userId is null)
        {
            return TypedResults.Unauthorized();
        }

        try
        {
            var result = await outfitService.GetUserOutfitsAsync(userId.Value, page, page_size, cancellationToken);
            return TypedResults.Ok(result);
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        {
            logger.LogError(ex, "Database failure while reading saved outfits for user {UserId}.", userId);
            return TypedResults.Problem(
                statusCode: StatusCodes.Status503ServiceUnavailable,
                title: "outfit_storage_unavailable",
                detail: "Unable to read saved outfits from database. Please try again later.");
        }
    }

    private static async Task<IResult> GetOutfitDetailAsync(
        int id,
        HttpContext httpContext,
        ISavedOutfitService outfitService,
        ILogger<SavedOutfitService> logger,
        CancellationToken cancellationToken)
    {
        var userId = AiHistoryEndpoints.GetAuthenticatedUserId(httpContext);
        if (userId is null)
        {
            return TypedResults.Unauthorized();
        }

        try
        {
            var result = await outfitService.GetOutfitDetailAsync(userId.Value, id, cancellationToken);
            if (result is null)
            {
                return TypedResults.NotFound(new { message = $"Saved outfit with ID {id} not found." });
            }

            return TypedResults.Ok(result);
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        {
            logger.LogError(ex, "Database failure while reading outfit detail {Id} for user {UserId}.", id, userId);
            return TypedResults.Problem(
                statusCode: StatusCodes.Status503ServiceUnavailable,
                title: "outfit_storage_unavailable",
                detail: "Unable to read outfit detail from database. Please try again later.");
        }
    }

    private static async Task<IResult> RenameOutfitAsync(
        int id,
        RenameOutfitRequest request,
        HttpContext httpContext,
        ISavedOutfitService outfitService,
        ILogger<SavedOutfitService> logger,
        CancellationToken cancellationToken)
    {
        var userId = AiHistoryEndpoints.GetAuthenticatedUserId(httpContext);
        if (userId is null)
        {
            return TypedResults.Unauthorized();
        }

        if (string.IsNullOrWhiteSpace(request?.Name))
        {
            return TypedResults.Problem(
                statusCode: StatusCodes.Status422UnprocessableEntity,
                title: "invalid_name",
                detail: "Outfit name cannot be empty.");
        }

        try
        {
            var result = await outfitService.RenameOutfitAsync(userId.Value, id, request.Name, cancellationToken);
            if (result is null)
            {
                return TypedResults.NotFound(new { message = $"Saved outfit with ID {id} not found." });
            }

            return TypedResults.Ok(result);
        }
        catch (ArgumentException ex)
        {
            return TypedResults.Problem(
                statusCode: StatusCodes.Status400BadRequest,
                title: "invalid_outfit_data",
                detail: ex.Message);
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        {
            logger.LogError(ex, "Database failure while renaming outfit {Id} for user {UserId}.", id, userId);
            return TypedResults.Problem(
                statusCode: StatusCodes.Status503ServiceUnavailable,
                title: "outfit_storage_unavailable",
                detail: "Unable to rename outfit in database. Please try again later.");
        }
    }

    private static async Task<IResult> UpdateOutfitAsync(
        int id,
        UpdateSavedOutfitRequest request,
        HttpContext httpContext,
        ISavedOutfitService outfitService,
        ILogger<SavedOutfitService> logger,
        CancellationToken cancellationToken)
    {
        var userId = AiHistoryEndpoints.GetAuthenticatedUserId(httpContext);
        if (userId is null)
        {
            return TypedResults.Unauthorized();
        }

        try
        {
            var result = await outfitService.UpdateOutfitAsync(userId.Value, id, request, cancellationToken);
            if (result is null)
            {
                return TypedResults.NotFound(new { message = $"Saved outfit with ID {id} not found." });
            }

            return TypedResults.Ok(result);
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        {
            logger.LogError(ex, "Database failure while updating outfit {Id} for user {UserId}.", id, userId);
            return TypedResults.Problem(
                statusCode: StatusCodes.Status503ServiceUnavailable,
                title: "outfit_storage_unavailable",
                detail: "Unable to update outfit in database. Please try again later.");
        }
    }

    private static async Task<IResult> DeleteOutfitAsync(
        int id,
        HttpContext httpContext,
        ISavedOutfitService outfitService,
        ILogger<SavedOutfitService> logger,
        CancellationToken cancellationToken)
    {
        var userId = AiHistoryEndpoints.GetAuthenticatedUserId(httpContext);
        if (userId is null)
        {
            return TypedResults.Unauthorized();
        }

        try
        {
            var deleted = await outfitService.DeleteOutfitAsync(userId.Value, id, cancellationToken);
            if (!deleted)
            {
                return TypedResults.NotFound(new { message = $"Saved outfit with ID {id} not found." });
            }

            return TypedResults.NoContent();
        }
        catch (Exception ex) when (ex is SqlException or TimeoutException)
        {
            logger.LogError(ex, "Database failure while deleting outfit {Id} for user {UserId}.", id, userId);
            return TypedResults.Problem(
                statusCode: StatusCodes.Status503ServiceUnavailable,
                title: "outfit_storage_unavailable",
                detail: "Unable to delete outfit from database. Please try again later.");
        }
    }
}
