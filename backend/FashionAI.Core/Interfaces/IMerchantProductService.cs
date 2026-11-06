using FashionAI.Core.DTOs.Merchant;

namespace FashionAI.Core.Interfaces;

public interface IMerchantProductService
{
    Task<PagedMerchantProductsResponse> GetProductsAsync(
        int userId,
        int page,
        int pageSize,
        string? search,
        string? status,
        string? style,
        CancellationToken cancellationToken);

    Task<MerchantProductDto?> GetProductByIdAsync(int userId, int productId, CancellationToken cancellationToken);

    Task<MerchantProductDto> CreateProductAsync(int userId, CreateMerchantProductRequest request, CancellationToken cancellationToken);

    Task<MerchantProductDto?> UpdateProductAsync(int userId, int productId, UpdateMerchantProductRequest request, CancellationToken cancellationToken);

    Task<bool> DeleteProductAsync(int userId, int productId, CancellationToken cancellationToken);
}

