using FashionAI.Core.Catalog;

namespace FashionAI.Infrastructure.Catalog;

internal static class CatalogImage
{
    // Uploaded raster images are stored in a dedicated nvarchar(max) column, not the legacy URL column.
    public static string Normalize(string value)
    {
        if (value.StartsWith("data:", StringComparison.Ordinal))
        {
            var separator = value.IndexOf(',');
            if (separator < 0 || value.Length > 2800000 ||
                !value[..separator].StartsWith("data:image/", StringComparison.OrdinalIgnoreCase) ||
                !value[..separator].EndsWith(";base64", StringComparison.OrdinalIgnoreCase)) throw Invalid();
            byte[] bytes;
            try { bytes = Convert.FromBase64String(value[(separator + 1)..]); }
            catch (FormatException) { throw Invalid(); }
            if (bytes.Length is 0 or > 2097152) throw Invalid();
            string? mime = null;
            if (bytes.AsSpan().StartsWith(new byte[] { 137, 80, 78, 71, 13, 10, 26, 10 })) mime = "image/png";
            else if (bytes.AsSpan().StartsWith(new byte[] { 255, 216, 255 })) mime = "image/jpeg";
            else if (bytes.AsSpan().StartsWith("GIF87a"u8) || bytes.AsSpan().StartsWith("GIF89a"u8)) mime = "image/gif";
            else if (bytes.Length >= 12 && bytes.AsSpan(0, 4).SequenceEqual("RIFF"u8) && bytes.AsSpan(8, 4).SequenceEqual("WEBP"u8)) mime = "image/webp";
            if (mime is null) throw Invalid();
            return $"data:{mime};base64,{Convert.ToBase64String(bytes)}";
        }
        if (value.Length > 500 || !Uri.TryCreate(value, UriKind.Absolute, out var url) || url.Scheme is not ("http" or "https"))
            throw Invalid();
        return value;
    }
    private static CatalogException Invalid() => new(400, "Ảnh phải là PNG, JPEG, GIF, WebP tối đa 2 MB hoặc URL ảnh hợp lệ tối đa 500 ký tự.");
}
