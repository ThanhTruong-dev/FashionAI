using FashionAI.Core.Interfaces;
using Microsoft.Extensions.Hosting;

namespace FashionAI.Infrastructure.Services;

public sealed class CampaignImageStorage(IHostEnvironment environment) : ICampaignImageStorage
{
    public async Task<string> SaveAsync(int userId, Stream content, string fileName, CancellationToken cancellationToken)
    {
        var extension = Path.GetExtension(fileName).ToLowerInvariant();
        using var buffer = new MemoryStream();
        var chunk = new byte[81920];
        int count;
        while ((count = await content.ReadAsync(chunk, cancellationToken)) > 0)
        {
            if (buffer.Length + count > 10 * 1024 * 1024) throw new ArgumentException("Ảnh không được vượt quá 10 MB.");
            buffer.Write(chunk, 0, count);
        }
        var bytes = buffer.ToArray();
        var valid = extension switch
        {
            ".jpg" or ".jpeg" => bytes.Length > 3 && bytes[0] == 255 && bytes[1] == 216 && bytes[2] == 255,
            ".png" => bytes.AsSpan().StartsWith(new byte[] { 137, 80, 78, 71, 13, 10, 26, 10 }),
            ".webp" => bytes.Length > 12 && bytes.AsSpan(0, 4).SequenceEqual("RIFF"u8) && bytes.AsSpan(8, 4).SequenceEqual("WEBP"u8),
            _ => false
        };
        if (!valid) throw new ArgumentException("Chỉ chấp nhận nội dung ảnh JPG, PNG hoặc WebP hợp lệ.");
        var folder = Path.Combine(environment.ContentRootPath, "uploads", "campaigns", userId.ToString());
        Directory.CreateDirectory(folder);
        var name = $"{Guid.NewGuid():N}{extension}";
        await File.WriteAllBytesAsync(Path.Combine(folder, name), bytes, cancellationToken);
        return $"/uploads/campaigns/{userId}/{name}";
    }
}
