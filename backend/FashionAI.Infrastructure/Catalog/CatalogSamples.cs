namespace FashionAI.Infrastructure.Catalog;

internal static class CatalogSamples
{
    // Identify only the original fixture links. A real link entered by the operator
    // must remain selectable even when it replaces an example product's link.
    private static readonly IReadOnlyDictionary<string, string> Links = new Dictionary<string, string>
    {
        ["fashion-demo-shirt-cotton-essential"] = "https://shopee.vn/linen-studio/somi-cotton-essential",
        ["fashion-demo-trousers-tailored"] = "https://www.lazada.vn/products/linen-studio-tailored-straight",
        ["fashion-demo-blazer-sand"] = "https://shopee.vn/linen-studio/blazer-linen-sand",
        ["fashion-demo-loafer-classic"] = "https://shopee.vn/linen-studio/loafer-classic",
        ["fashion-demo-basic-tee"] = "https://www.lazada.vn/products/linen-studio-basic-tee",
        ["fashion-demo-linen-midi-dress"] = "https://shopee.vn/linen-studio/dam-linen-midi"
    };

    public static bool IsSample(string slug, string storeUrl) =>
        Links.TryGetValue(slug, out var example) && string.Equals(example, storeUrl.TrimEnd('/'), StringComparison.OrdinalIgnoreCase);
}
