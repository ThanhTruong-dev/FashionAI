namespace FashionAI.Core.Contracts.SavedOutfits;

public interface ISavedOutfitService
{
    Task<SavedOutfitDetailDto> SaveOutfitAsync(
        int userId,
        SaveOutfitRequest request,
        CancellationToken cancellationToken = default);

    Task<SavedOutfitPageResponse> GetUserOutfitsAsync(
        int userId,
        int page = 1,
        int pageSize = 20,
        CancellationToken cancellationToken = default);

    Task<SavedOutfitDetailDto?> GetOutfitDetailAsync(
        int userId,
        int outfitId,
        CancellationToken cancellationToken = default);

    Task<SavedOutfitDetailDto?> RenameOutfitAsync(
        int userId,
        int outfitId,
        string newName,
        CancellationToken cancellationToken = default);

    Task<SavedOutfitDetailDto?> UpdateOutfitAsync(
        int userId,
        int outfitId,
        UpdateSavedOutfitRequest request,
        CancellationToken cancellationToken = default);

    Task<bool> DeleteOutfitAsync(
        int userId,
        int outfitId,
        CancellationToken cancellationToken = default);
}

