using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json.Nodes;
using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Auth;
using FashionAI.Core.Entities;
using FashionAI.Infrastructure.Data;
using FashionAI.Infrastructure.Services;
using Microsoft.EntityFrameworkCore;

internal static class MerchantHttpChecks
{
    public static async Task RunAsync(string endpoint, string database, AppDbContext db, AuthService auth,
        LoginSessionContext session, List<User> users, MerchantEnrollmentRequest enrollment)
    {
        var uri = new Uri(endpoint);
        if (!uri.IsLoopback || uri.Scheme != "http") throw new InvalidOperationException("Expected a local test API.");
        using var http = new HttpClient(new HttpClientHandler { AllowAutoRedirect = false }) { BaseAddress = uri };
        using var probe = await http.GetAsync("catalog/settings");
        if (!probe.Headers.TryGetValues("X-FashionAI-Test-Database", out var markers) || markers.Single() != database)
            throw new InvalidOperationException("API must use the same isolated test database.");

        int calls = 0;
        async Task<JsonNode?> Send(HttpMethod method, string path, string? token, int expected, object? body = null)
        {
            using var request = new HttpRequestMessage(method, path);
            if (token != null) request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
            if (body != null) request.Content = JsonContent.Create(body);
            using var response = await http.SendAsync(request);
            if ((int)response.StatusCode != expected)
                throw new Exception($"{method} {path}: expected {expected}, received {(int)response.StatusCode}.");
            calls++;
            if (expected is not (200 or 201)) return null;
            var payload = await response.Content.ReadFromJsonAsync<JsonNode>();
            return payload is JsonObject responseObject && responseObject.ContainsKey("data") ? payload["data"] : payload;
        }
        async Task<string> Token(User user) => (await auth.CreateSessionAsync(user.PublicId, session, default)).Data!.AccessToken;
        static void Require(bool valid, string message) { if (!valid) throw new Exception(message); }

        const string application = "users/me/merchant-registration";
        const string settings = "catalog/settings";
        var admin = await Token(users[2]);
        var owners = users.Skip(5).ToArray();
        var rejected = owners[2];
        var shops = new List<int>();
        var applicantToken = await Token(owners[0]);
        var contract = await Send(HttpMethod.Get, application + "/contract", applicantToken, 200);
        Require((string?)contract?["version"] == enrollment.ContractVersion &&
            !string.IsNullOrWhiteSpace((string?)contract["content"]), "Current contract terms are available.");
        await Send(HttpMethod.Post, application, applicantToken, 400, new {
            enrollment.LegalName, enrollment.ContactPhone, enrollment.ContractVersion, acceptContract = false });
        Require(!await db.Merchants.AnyAsync(m => m.OwnerUserId == owners[0].Id), "Invalid application creates no profile.");
        foreach (var owner in owners)
        {
            var token = await Token(owner);
            var submitted = await Send(HttpMethod.Post, application, token, 200, enrollment);
            Require((string?)submitted?["role"] == "Shopper", "Pending session role");
            var status = await Send(HttpMethod.Get, application, token, 200);
            Require((string?)status?["merchantStatus"] == "pending" && (bool?)status["isMerchant"] == false, "Pending application visibility");
            await Send(HttpMethod.Post, application, token, 200, enrollment);
            shops.Add(await db.Merchants.Where(m => m.OwnerUserId == owner.Id).Select(m => m.Id).SingleAsync());
            await Send(HttpMethod.Post, "merchants/products", token, 403, new { });
            await Send(HttpMethod.Put, settings, token, 403, new { storeName = "Pending" });
        }

        string Review(int i) => $"admin/merchants/{shops[i]}/verification-review";
        await Send(HttpMethod.Post, Review(2), admin, 400, new { decision = "reject", note = " " });
        await Send(HttpMethod.Post, Review(2), admin, 200, new { decision = "reject", note = "Thông tin chưa hợp lệ" });
        var rejectedStatus = await Send(HttpMethod.Get, application, await Token(rejected), 200);
        Require((string?)rejectedStatus?["merchantStatus"] == "rejected" && (string?)rejectedStatus["reviewNote"] == "Thông tin chưa hợp lệ", "Rejection status and note");
        await Send(HttpMethod.Post, "merchants/products", await Token(rejected), 403, new { });
        await Send(HttpMethod.Post, Review(2), admin, 409, new { decision = "approve" });
        await Send(HttpMethod.Post, Review(0), admin, 200, new { decision = "request_changes", note = "Bổ sung hồ sơ" });
        for (var i = 0; i < 2; i++)
            await Send(HttpMethod.Post, Review(i), admin, 200, new { decision = "approve" });

        var tokenA = await Token(owners[0]);
        var tokenB = await Token(owners[1]);
        await Send(HttpMethod.Get, "merchants/products", tokenA, 200);
        await Send(HttpMethod.Put, settings, tokenA, 200, new { storeName = "HTTP A", lowStockThreshold = 2, recommendationLimit = 3, revision = 0 });
        await Send(HttpMethod.Put, settings, tokenB, 200, new { storeName = "HTTP B", lowStockThreshold = 7, recommendationLimit = 8, revision = 0 });
        await Send(HttpMethod.Put, settings, tokenA, 409, new { storeName = "Stale", revision = 0 });
        var a = await Send(HttpMethod.Get, settings, tokenA, 200);
        var b = await Send(HttpMethod.Get, settings, tokenB, 200);
        Require((string?)a?["storeName"] == "HTTP A" && (int?)a["lowStockThreshold"] == 2 &&
            (string?)b?["storeName"] == "HTTP B" && (int?)b["recommendationLimit"] == 8, "Settings are isolated on readback");
        Console.WriteLine($"PASS: {calls} HTTP expectations for enrollment, authorization, approval, rejection and store settings.");
        await PartialStoriesHttpChecks.RunAsync(db, Send, owners, shops, tokenA, tokenB, admin, await Token(rejected));
    }
}
