namespace FashionAI.Core.Contracts.Catalog;

public interface IHmCatalogImageService
{
    Task<HmCatalogImage?> GetImageAsync(string articleId, CancellationToken cancellationToken = default);
}

public sealed record HmCatalogImage(byte[] Bytes);

public sealed class HmCatalogImageUnavailableException(string message, Exception? innerException = null)
    : Exception(message, innerException);
