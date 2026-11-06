// Standalone console example. Not part of or a change to Backend C#.
// Args: http://127.0.0.1:8000 path/to/image.jpg path/to/request.json
using System;
using System.IO;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;

if (args.Length != 3)
    throw new ArgumentException("Expected AI base URL, image path, request JSON path");

using var client = new HttpClient {
    BaseAddress = new Uri(args[0].TrimEnd('/') + "/"),
    Timeout = TimeSpan.FromSeconds(240)
};
using var request = JsonDocument.Parse(await File.ReadAllTextAsync(args[2]));
using var multipart = new MultipartFormDataContent();
foreach (var name in new[] { "products", "preferences", "filters", "catalog_status" })
{
    if (request.RootElement.TryGetProperty(name, out var value))
        multipart.Add(new StringContent(value.GetRawText(), Encoding.UTF8), name);
}
var mime = Path.GetExtension(args[1]).ToLowerInvariant() switch {
    ".jpg" or ".jpeg" => "image/jpeg",
    ".png" => "image/png",
    ".webp" => "image/webp",
    _ => throw new ArgumentException("Only JPEG/PNG/WEBP supported")
};
var image = new StreamContent(File.OpenRead(args[1]));
image.Headers.ContentType = new MediaTypeHeaderValue(mime);
multipart.Add(image, "image", Path.GetFileName(args[1]));
using var response = await client.PostAsync("v1/analyze-and-recommend", multipart);
var body = await response.Content.ReadAsStringAsync();
if (!response.IsSuccessStatusCode)
    throw new HttpRequestException($"AI returned {(int)response.StatusCode}: {body}");
using var result = JsonDocument.Parse(body);
Console.WriteLine($"Status: {result.RootElement.GetProperty("status").GetString()}");
Console.WriteLine($"Items: {result.RootElement.GetProperty("returned_count").GetInt32()}");
Console.WriteLine(body); // Inspect analysis.warnings and catalog_status, including HTTP 200.
