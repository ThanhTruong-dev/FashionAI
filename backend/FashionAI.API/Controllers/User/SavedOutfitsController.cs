using FashionAI.API.Authorization;
using FashionAI.Core.Common;
using FashionAI.Core.Contracts.SavedOutfits;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Data.SqlClient;

namespace FashionAI.API.Controllers.User;

[ApiController]
[Authorize]
public sealed class SavedOutfitsController(
    ISavedOutfitService outfitService,
    ILogger<SavedOutfitsController> logger) : ControllerBase
{
    [HttpPost("/api/v1/saved-outfits/", Name = "CreateSavedOutfit")]
    public Task<IActionResult> Create(SaveOutfitRequest request, CancellationToken cancellationToken) =>
        CreateAsync(request, cancellationToken);

    [HttpPost("/api/v1/recommendations/outfits/", Name = "RecCreateSavedOutfit")]
    public Task<IActionResult> CreateRecommendationAlias(SaveOutfitRequest request, CancellationToken cancellationToken) =>
        CreateAsync(request, cancellationToken);

    [HttpGet("/api/v1/saved-outfits/", Name = "GetUserSavedOutfits")]
    public Task<IActionResult> GetAll(
        [FromQuery] int page = 1,
        [FromQuery(Name = "page_size")] int pageSize = 20,
        CancellationToken cancellationToken = default) =>
        GetAllAsync(page, pageSize, cancellationToken);

    [HttpGet("/api/v1/recommendations/outfits/", Name = "RecGetUserSavedOutfits")]
    public Task<IActionResult> GetAllRecommendationAlias(
        [FromQuery] int page = 1,
        [FromQuery(Name = "page_size")] int pageSize = 20,
        CancellationToken cancellationToken = default) =>
        GetAllAsync(page, pageSize, cancellationToken);

    [HttpGet("/api/v1/saved-outfits/{id:int}", Name = "GetSavedOutfitDetail")]
    public Task<IActionResult> GetDetail(int id, CancellationToken cancellationToken) =>
        GetDetailAsync(id, cancellationToken);

    [HttpGet("/api/v1/recommendations/outfits/{id:int}", Name = "RecGetSavedOutfitDetail")]
    public Task<IActionResult> GetDetailRecommendationAlias(int id, CancellationToken cancellationToken) =>
        GetDetailAsync(id, cancellationToken);

    [HttpPatch("/api/v1/saved-outfits/{id:int}", Name = "UpdateSavedOutfitPartial")]
    public Task<IActionResult> Patch(int id, UpdateSavedOutfitRequest request, CancellationToken cancellationToken) =>
        UpdateAsync(id, request, cancellationToken);

    [HttpPatch("/api/v1/recommendations/outfits/{id:int}", Name = "RecUpdateSavedOutfitPartial")]
    public Task<IActionResult> PatchRecommendationAlias(int id, UpdateSavedOutfitRequest request, CancellationToken cancellationToken) =>
        UpdateAsync(id, request, cancellationToken);

    [HttpPatch("/api/v1/saved-outfits/{id:int}/rename", Name = "RenameSavedOutfitExplicit")]
    public Task<IActionResult> Rename(int id, RenameOutfitRequest request, CancellationToken cancellationToken) =>
        RenameAsync(id, request, cancellationToken);

    [HttpPatch("/api/v1/recommendations/outfits/{id:int}/rename", Name = "RecRenameSavedOutfitExplicit")]
    public Task<IActionResult> RenameRecommendationAlias(int id, RenameOutfitRequest request, CancellationToken cancellationToken) =>
        RenameAsync(id, request, cancellationToken);

    [HttpPut("/api/v1/saved-outfits/{id:int}", Name = "UpdateSavedOutfit")]
    public Task<IActionResult> Put(int id, UpdateSavedOutfitRequest request, CancellationToken cancellationToken) =>
        UpdateAsync(id, request, cancellationToken);

    [HttpPut("/api/v1/recommendations/outfits/{id:int}", Name = "RecUpdateSavedOutfit")]
    public Task<IActionResult> PutRecommendationAlias(int id, UpdateSavedOutfitRequest request, CancellationToken cancellationToken) =>
        UpdateAsync(id, request, cancellationToken);

    [HttpDelete("/api/v1/saved-outfits/{id:int}", Name = "DeleteSavedOutfit")]
    public Task<IActionResult> Delete(int id, CancellationToken cancellationToken) =>
        DeleteAsync(id, cancellationToken);

    [HttpDelete("/api/v1/recommendations/outfits/{id:int}", Name = "RecDeleteSavedOutfit")]
    public Task<IActionResult> DeleteRecommendationAlias(int id, CancellationToken cancellationToken) =>
        DeleteAsync(id, cancellationToken);

    private async Task<IActionResult> CreateAsync(SaveOutfitRequest request, CancellationToken cancellationToken)
    {
        var userId = GetUserId();
        if (userId is null) return Unauthorized();

        try
        {
            var result = await outfitService.SaveOutfitAsync(userId.Value, request, cancellationToken);
            return Created($"/api/v1/saved-outfits/{result.Id}", ApiResponse<object?>.Ok(result));
        }
        catch (ArgumentException exception)
        {
            return StatusCode(StatusCodes.Status400BadRequest, Problem("invalid_outfit_data", exception.Message));
        }
        catch (KeyNotFoundException exception)
        {
            return NotFound(new { message = exception.Message });
        }
        catch (Exception exception) when (exception is SqlException or TimeoutException)
        {
            logger.LogError(exception, "Database failure while saving outfit for user {UserId}.", userId);
            return StorageUnavailable("Unable to save outfit to database. Please try again later.");
        }
    }

    private async Task<IActionResult> GetAllAsync(int page, int pageSize, CancellationToken cancellationToken)
    {
        var userId = GetUserId();
        if (userId is null) return Unauthorized();

        try
        {
            var result = await outfitService.GetUserOutfitsAsync(userId.Value, page, pageSize, cancellationToken);
            return Ok(ApiResponse<object?>.Ok(result));
        }
        catch (Exception exception) when (exception is SqlException or TimeoutException)
        {
            logger.LogError(exception, "Database failure while reading saved outfits for user {UserId}.", userId);
            return StorageUnavailable("Unable to read saved outfits from database. Please try again later.");
        }
    }

    private async Task<IActionResult> GetDetailAsync(int id, CancellationToken cancellationToken)
    {
        var userId = GetUserId();
        if (userId is null) return Unauthorized();

        try
        {
            var result = await outfitService.GetOutfitDetailAsync(userId.Value, id, cancellationToken);
            return result is null
                ? NotFound(new { message = $"Saved outfit with ID {id} not found." })
                : Ok(ApiResponse<object?>.Ok(result));
        }
        catch (Exception exception) when (exception is SqlException or TimeoutException)
        {
            logger.LogError(exception, "Database failure while reading outfit detail {OutfitId} for user {UserId}.", id, userId);
            return StorageUnavailable("Unable to read outfit detail from database. Please try again later.");
        }
    }

    private async Task<IActionResult> RenameAsync(int id, RenameOutfitRequest request, CancellationToken cancellationToken)
    {
        var userId = GetUserId();
        if (userId is null) return Unauthorized();

        if (string.IsNullOrWhiteSpace(request?.Name))
        {
            return StatusCode(StatusCodes.Status422UnprocessableEntity,
                Problem("invalid_name", "Outfit name cannot be empty."));
        }

        try
        {
            var result = await outfitService.RenameOutfitAsync(userId.Value, id, request.Name, cancellationToken);
            return result is null
                ? NotFound(new { message = $"Saved outfit with ID {id} not found." })
                : Ok(ApiResponse<object?>.Ok(result));
        }
        catch (ArgumentException exception)
        {
            return StatusCode(StatusCodes.Status400BadRequest, Problem("invalid_outfit_data", exception.Message));
        }
        catch (Exception exception) when (exception is SqlException or TimeoutException)
        {
            logger.LogError(exception, "Database failure while renaming outfit {OutfitId} for user {UserId}.", id, userId);
            return StorageUnavailable("Unable to rename outfit in database. Please try again later.");
        }
    }

    private async Task<IActionResult> UpdateAsync(int id, UpdateSavedOutfitRequest request, CancellationToken cancellationToken)
    {
        var userId = GetUserId();
        if (userId is null) return Unauthorized();

        try
        {
            var result = await outfitService.UpdateOutfitAsync(userId.Value, id, request, cancellationToken);
            return result is null
                ? NotFound(new { message = $"Saved outfit with ID {id} not found." })
                : Ok(ApiResponse<object?>.Ok(result));
        }
        catch (Exception exception) when (exception is SqlException or TimeoutException)
        {
            logger.LogError(exception, "Database failure while updating outfit {OutfitId} for user {UserId}.", id, userId);
            return StorageUnavailable("Unable to update outfit in database. Please try again later.");
        }
    }

    private async Task<IActionResult> DeleteAsync(int id, CancellationToken cancellationToken)
    {
        var userId = GetUserId();
        if (userId is null) return Unauthorized();

        try
        {
            return await outfitService.DeleteOutfitAsync(userId.Value, id, cancellationToken)
                ? NoContent()
                : NotFound(new { message = $"Saved outfit with ID {id} not found." });
        }
        catch (Exception exception) when (exception is SqlException or TimeoutException)
        {
            logger.LogError(exception, "Database failure while deleting outfit {OutfitId} for user {UserId}.", id, userId);
            return StorageUnavailable("Unable to delete outfit from database. Please try again later.");
        }
    }

    private int? GetUserId() => AuthenticatedUserResolver.GetUserId(HttpContext);

    private IActionResult StorageUnavailable(string detail) =>
        StatusCode(StatusCodes.Status503ServiceUnavailable, Problem("outfit_storage_unavailable", detail));

    private static ProblemDetails Problem(string title, string detail) => new() { Title = title, Detail = detail };
}
