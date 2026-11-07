namespace FashionAI.Core.Interfaces;

public interface ICampaignImageStorage
{
    Task<string> SaveAsync(int userId, Stream content, string fileName, CancellationToken cancellationToken);
}

public sealed record CampaignImageResponse(string ImageUrl);
