using System.Text.Json.Nodes;
using FashionAI.Core.Entities;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

internal static class PartialStoriesHttpChecks
{
    private const string Pixel = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/l2QAAAAASUVORK5CYII=";

    public static async Task RunAsync(AppDbContext db, Func<HttpMethod, string, string?, int, object?, Task<JsonNode?>> send,
        User[] owners, List<int> shops, string tokenA, string tokenB, string admin, string shopper)
    {
        var key = "qa-" + Guid.NewGuid().ToString("N")[..12];
        var category = new ProductCategory { Name = key, Code = key };
        var style = new Style { Name = key, Code = key };
        Product ProductFor(int merchant, string suffix, decimal price) => new()
        {
            MerchantId = shops[merchant], Category = category, Style = style, Name = key + " " + suffix,
            Slug = key + "-" + suffix, Price = price, Stock = 2, ExternalUrl = "https://example.org/products/" + suffix,
            ImageUsageConfirmed = true
        };
        var productA = ProductFor(0, "linen", 120000);
        var productB = ProductFor(1, "cotton", 250000);
        var rejected = ProductFor(2, "hidden", 150000);
        var platform = new ExternalProduct
        {
            Source = "shopee", SourceProductCode = key, Name = key + " wool", Price = 150000,
            Category = category, Style = style, ProductUrl = "https://example.org/products/wool", ImageUrl = "http://localhost:5089/uploads/products/qa-external.png"
        };
        var calls = 0;
        async Task<JsonNode?> Request(HttpMethod method, string route, string? token = null, int status = 200, object? body = null)
        {
            var result = await send(method, route, token, status, body);
            calls++;
            return result;
        }
        var get = HttpMethod.Get;
        var post = HttpMethod.Post;
        var put = HttpMethod.Put;
        int occasionId = 0;

        try
        {
            db.AddRange(productA, productB, rejected, platform, new ProductImage { Product = productA, ImageUrl = "/uploads/products/qa-internal.png" });
            db.ProductTrendAnalyses.AddRange(
                new ProductTrendAnalysis { Product = productA, NegativePercentage = 50, PositivePercentage = 50, AnalyzedCommentCount = 2 },
                new ProductTrendAnalysis { Product = productB, NegativePercentage = 0, AnalyzedCommentCount = 0 });
            await db.SaveChangesAsync();

            var search = $"recommendation-products?search={key}&category_id={category.Id}&style_id={style.Id}&min_price=100000&max_price=200000";
            var filtered = await Request(get, search);
            var results = Items(filtered, "products");
            Require((long?)filtered?["total_count"] == 2 && results.Count == 2, "U07: combined filters include both product sources and hide rejected shops.");
            Require(results.Select(row => (string?)row?["source"]).ToHashSet().SetEquals(["sql_server", "external"]) &&
                results.All(row => !string.IsNullOrWhiteSpace((string?)row?["image_url"]) && !string.IsNullOrWhiteSpace((string?)row?["product_url"])),
                "U07: both sources have a picture and purchase link.");
            Require((long?)(await Request(get, search + "&source=external"))?["total_count"] == 1, "U07: source filter.");
            Require((bool?)(await Request(get, search + "&page_size=1"))?["has_more"] == true, "U07: first page.");
            Require((bool?)(await Request(get, search + "&page_size=1&page=2"))?["has_more"] == false, "U07: last page.");
            Require((long?)(await Request(get, "recommendation-products?search=" + key + "-missing"))?["total_count"] == 0,
                "U07: no results with an unknown keyword.");
            await Request(get, "recommendation-products?min_price=2&max_price=1", status: 400);
            Console.WriteLine("PASS: U07 category, style, price and keyword across sources, images, purchase links, paging and empty results.");

            object Look(string title, int productId) => new { title, caption = "QA", imageUrl = Pixel,
                pins = new[] { new { productId, x = 0.25m, y = 0.75m } } };
            await Request(post, "catalog/looks", shopper, 403, Look(key, productA.Id));
            await Request(post, "catalog/looks", tokenA, 400, Look(key, productB.Id));
            var lookA = await Request(post, "catalog/looks", tokenA, 201, Look(key, productA.Id));
            var lookB = await Request(post, "catalog/looks", tokenB, 201, Look(key, productB.Id));
            var lookAId = (int)lookA!["id"]!;
            var lookBId = (int)lookB!["id"]!;
            await Request(put, $"catalog/looks/{lookAId}", tokenB, 403, Look(key, productB.Id));
            await Request(HttpMethod.Delete, $"catalog/looks/{lookAId}", tokenB, 403);
            await Request(put, $"catalog/looks/{lookAId}", tokenA, body: Look(key + " updated", productA.Id));
            var shopA = await Request(get, $"catalog/shops/{owners[0].Id}");
            var shopB = await Request(get, $"catalog/shops/{owners[1].Id}");
            Require((string?)shopA?["storeName"] == "HTTP A" && (string?)shopB?["storeName"] == "HTTP B", "M01: public names match per-shop settings.");
            Require((int?)Items(shopA, "looks").Single()?["id"] == lookAId && (int?)Items(shopB, "looks").Single()?["id"] == lookBId &&
                (string?)Items(shopA, "looks").Single()?["title"] == key + " updated", "M01: public views only return their own updated looks.");
            Require((int?)Items(shopA, "products").Single()?["id"] == productA.Id &&
                (decimal?)Items(Items(shopA, "looks").Single(), "pins").Single()?["x"] == 0.25m, "M01: attached product and image coordinate.");
            Require((int?)Items(await Request(get, "catalog/shops/mine", tokenA), "looks").Single()?["id"] == lookAId, "M01: Studio lists its own look.");
            await Request(get, $"catalog/shops/{owners[2].Id}", status: 404);
            await Request(HttpMethod.Delete, $"catalog/looks/{lookAId}", tokenA);
            Require(Items(await Request(get, $"catalog/shops/{owners[0].Id}"), "looks").Count == 0, "M01: deleted look disappears publicly.");
            Console.WriteLine("PASS: M01 create, update, pin, delete and read two separate stores anonymously with permission checks.");

            const string masterData = "admin/master-data";
            var createOccasion = new { groupType = "Occasion", code = key, displayName = key, displayOrder = 1, isActive = true };
            await Request(post, masterData, shopper, 403, createOccasion);
            var occasion = await Request(post, masterData, admin, 201, createOccasion);
            occasionId = (int)occasion!["id"]!;
            await Request(post, masterData, admin, 409, createOccasion);
            await Request(put, $"{masterData}/Occasion/{occasionId}", admin,
                body: new { code = key, displayName = key + " updated", displayOrder = 1, isActive = true });
            Require((await Request(get, "master-data/Occasion"))!.AsArray().Any(row =>
                (string?)row?["displayName"] == key + " updated" && (int?)row?["id"] == occasionId),
                "A03: updated value is available to selectors from public active options.");
            Require((await Request(get, "master-data/StyleTag"))!.AsArray().Any(row =>
                    (string?)row?["code"] == key && (int?)row?["id"] == style.Id) &&
                (await Request(get, "master-data/ProductCategory"))!.AsArray().Any(row =>
                    (string?)row?["code"] == key && (int?)row?["id"] == category.Id),
                "A03/U07: live style and category options carry their actual filter IDs.");
            var profile = new { height = 160, weight = 50, favoriteStyles = new[] { style.Name }, minBudget = 100000,
                maxBudget = 300000, preferredOccasions = new[] { key } };
            await Request(put, "users/me/fashion-profile", shopper, body: profile);
            await Request(HttpMethod.Patch, $"{masterData}/Occasion/{occasionId}/status", admin, body: new { isActive = false });
            Require(!(await Request(get, "master-data/Occasion"))!.AsArray().Any(row => (string?)row?["code"] == key), "A03: inactive values disappear from new choices.");
            await Request(put, "users/me/fashion-profile", shopper, 400, profile);
            await Request(HttpMethod.Patch, $"{masterData}/Occasion/{occasionId}/status", admin, body: new { isActive = true });
            await Request(put, "users/me/fashion-profile", shopper, body: profile);
            Console.WriteLine("PASS: A03 Occasion admin validation, options, status and fashion profile propagation.");

            const string charts = "admin/dashboard/charts?days=";
            foreach (var days in new[] { 7, 30, 90 })
            {
                var report = await Request(get, charts + days, admin);
                Require((int?)report?["period_days"] == days && Items(report, "daily_series").Count == days,
                    $"A05: dashboard data covers {days} days.");
            }
            await Request(get, charts + 91, admin, 400);
            await Request(get, charts + 90, shopper, 403);
            Console.WriteLine("PASS: A05 each of 7, 30, 90 days, bounds and role.");

            const string analyses = "ai/trends/analyses";
            await Request(get, analyses, status: 401);
            await Request(get, analyses, tokenB, 403);
            await Request(get, analyses + "?minNegative=101", admin, 400);
            var trendRows = await Request(get, analyses + $"?search={key}&minNegative=50", admin);
            Require((int?)trendRows?["total"] == 1 && (int?)Items(trendRows, "items").Single()?["product_id"] == productA.Id,
                "A07: exactly 50 percent meets the threshold.");
            Require((int?)(await Request(get, analyses + $"?search={key}&minNegative=50.01", admin))?["total"] == 0,
                "A07: the same product is excluded above its ratio.");
            var trendPage = await Request(get, analyses + $"?search={key}&page=2&pageSize=1", admin);
            Require((int?)trendPage?["total"] == 2 && (int?)Items(trendPage, "items").Single()?["analyzed_comment_count"] == 0,
                "A07: zero comments, paging and totals.");
            Console.WriteLine("PASS: A07 combined filters, threshold, no comments, pagination and role.");
        }
        finally
        {
            db.ChangeTracker.Clear();
            var authors = owners.Select(owner => owner.PublicId.ToString()).ToArray();
            await db.CatalogLooks.Where(item => authors.Contains(item.AuthorId)).ExecuteDeleteAsync();
            var productIds = new[] { productA.Id, productB.Id, rejected.Id };
            await db.ProductTrendAnalyses.Where(item => productIds.Contains(item.ProductId)).ExecuteDeleteAsync();
            await db.ProductImages.Where(item => productIds.Contains(item.ProductId)).ExecuteDeleteAsync();
            await db.Products.Where(item => productIds.Contains(item.Id)).ExecuteDeleteAsync();
            await db.ExternalProducts.Where(item => item.Id == platform.Id).ExecuteDeleteAsync();
            if (occasionId > 0)
            {
                var ownerId = owners[2].Id;
                await db.FashionProfileStyles.Where(item => item.FashionProfile.UserId == ownerId).ExecuteDeleteAsync();
                await db.FashionProfiles.Where(item => item.UserId == ownerId).ExecuteDeleteAsync();
                await db.Occasions.Where(item => item.Id == occasionId).ExecuteDeleteAsync();
            }
            await db.Styles.Where(item => item.Id == style.Id).ExecuteDeleteAsync();
            await db.ProductCategories.Where(item => item.Id == category.Id).ExecuteDeleteAsync();
            Require(!await db.Products.AnyAsync(item => productIds.Contains(item.Id)) &&
                !await db.CatalogLooks.AnyAsync(item => authors.Contains(item.AuthorId)), "Partial stories fixtures removed.");
        }
        Console.WriteLine($"PASS: {calls} HTTP expectations for U07, M01, A03, A05 and A07 on the isolated database.");
    }

    private static JsonArray Items(JsonNode? node, string key) => node?[key]?.AsArray() ?? [];
    private static void Require(bool valid, string message)
    {
        if (!valid) throw new InvalidOperationException(message);
    }
}
