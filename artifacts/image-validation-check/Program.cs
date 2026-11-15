using FashionAI.Core.Catalog;
using FashionAI.Infrastructure.Catalog;

var png = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/l9sAAAAASUVORK5CYII=";
var expected = "data:image/png;base64," + png;
foreach (var mime in new[] { "image/png", "image/jpeg", "image/jpg", "IMAGE/PNG" })
    if (CatalogImage.Normalize($"data:{mime};base64,{png}") != expected) throw new Exception("MIME normalization failed");
foreach (var invalid in new[] { "data:image/png;base64,YWJj", "data:image/svg+xml;base64,PHN2Zy8+", "data:text/html;base64," + png,
    "data:image/png;base64," + Convert.ToBase64String(new byte[2097153]) })
{
    try { CatalogImage.Normalize(invalid); throw new Exception("Invalid image accepted"); }
    catch (CatalogException ex) when (ex.StatusCode == 400) { }
}
if (CatalogImage.Normalize("https://example.com/photo.png") != "https://example.com/photo.png") throw new Exception("URL changed");
Console.WriteLine("PASS: valid image, mislabeled image MIME, MIME alias, invalid content, SVG rejection, 2 MB limit, URL preservation.");
if (!CatalogSamples.IsSample("fashion-demo-shirt-cotton-essential", "https://shopee.vn/linen-studio/somi-cotton-essential")) throw new Exception("Original fixture was not detected");
if (CatalogSamples.IsSample("fashion-demo-shirt-cotton-essential", "https://shopee.vn/product/123/456")) throw new Exception("Operator's real link treated as sample");
if (CatalogSamples.IsSample("fashion-user-product", "https://shopee.vn/product/123/456")) throw new Exception("Real product treated as sample");
Console.WriteLine("PASS: fixture links excluded while real operator links are retained.");
