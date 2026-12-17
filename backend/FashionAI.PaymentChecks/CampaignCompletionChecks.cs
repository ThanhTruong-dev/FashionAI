using FashionAI.Core.DTOs.Campaigns;
using FashionAI.Core.DTOs.Vip;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using FashionAI.Infrastructure.Repositories;
using FashionAI.Infrastructure.Services;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;

internal static class CampaignCompletionChecks
{
    public static async Task RunAsync()
    {
        var server = Environment.GetEnvironmentVariable("CAMPAIGN_TEST_SERVER") ?? @"lpc:.\SQLEXPRESS";
        if (!new[] { @"lpc:.\SQLEXPRESS", @".\SQLEXPRESS", "localhost,1433", "127.0.0.1,1433" }
            .Contains(server, StringComparer.OrdinalIgnoreCase))
            throw new InvalidOperationException("Campaign checks require a local SQL Server.");

        var connection = new SqlConnectionStringBuilder
        {
            DataSource = server,
            InitialCatalog = $"fashionai_test_campaign_completion_{Guid.NewGuid():N}",
            IntegratedSecurity = true,
            TrustServerCertificate = true
        };
        var options = new DbContextOptionsBuilder<AppDbContext>().UseSqlServer(connection.ConnectionString).Options;
        using var timeout = new CancellationTokenSource(TimeSpan.FromMinutes(3));
        var ct = timeout.Token;

        await using var db = new AppDbContext(options);
        Check(await db.Database.EnsureCreatedAsync(ct), "Created a new isolated SQL Server database.");

        var owner = new User { Username = "campaign_check", Email = "campaign@example.test", PasswordHash = "TEST_ONLY" };
        var merchant = new Merchant { OwnerUser = owner, ShopName = "Campaign check", Status = "verified" };
        var product = new Product
        {
            Merchant = merchant,
            Category = new ProductCategory { Name = "Campaign check", Code = "campaign-check" },
            Name = "Campaign check",
            Price = 100000,
            Stock = 3
        };

        var cutoff = DateTime.UtcNow;
        Campaign AddCampaign(string name, string status, DateTime endAt, Product? advertisedProduct = null)
        {
            var campaign = new Campaign
            {
                Merchant = merchant,
                Name = name,
                Status = status,
                StartAt = cutoff.AddDays(-2),
                EndAt = endAt,
                MaxBudget = 100000,
                Caption = "Campaign check",
                ImageUrl = "https://example.test/campaign.jpg"
            };
            db.CampaignProducts.Add(new CampaignProduct { Campaign = campaign, Product = advertisedProduct ?? product });
            return campaign;
        }

        var expired = AddCampaign("Expired", "active", cutoff.AddMinutes(-1));
        var boundary = AddCampaign("Boundary", "active", cutoff);
        var current = AddCampaign("Current", "active", cutoff.AddDays(1));
        var draft = AddCampaign("Draft", "draft", cutoff.AddHours(-1));
        var pending = AddCampaign("Pending", "pending_payment", cutoff.AddHours(-1));
        var cancelled = AddCampaign("Cancelled", "cancelled", cutoff.AddHours(-1));
        var paymentProduct = new Product { Merchant = merchant, Category = product.Category, Name = "Checkout product" };
        var paymentCampaign = AddCampaign("Payment", "pending_payment", cutoff.AddHours(1), paymentProduct);
        await db.SaveChangesAsync(ct);

        var repository = new CampaignRepository(db);
        var service = new CampaignService(repository);
        Check(await repository.CompleteExpiredAsync(cutoff, ct) == 2, "Expired only active campaigns at or past their end.");
        Check(await repository.CompleteExpiredAsync(cutoff, ct) == 0, "Repeated sweep made no additional changes.");

        async Task<string> StatusAsync(Campaign campaign) =>
            await db.Campaigns.AsNoTracking().Where(x => x.Id == campaign.Id).Select(x => x.Status).SingleAsync(ct);

        Check(await StatusAsync(boundary) == "expired", "Campaign expires at its end timestamp.");
        Check(await StatusAsync(current) == "active", "Campaign with time remaining stays active.");
        Check(await StatusAsync(draft) == "draft" && await StatusAsync(pending) == "pending_payment" &&
            await StatusAsync(cancelled) == "cancelled", "Draft, unpaid and cancelled campaigns keep their status.");

        var list = await service.GetMerchantCampaignsAsync(owner.Id, ct);
        Check(list.Single(x => x.CampaignId == expired.Id).Status == "expired", "Merchant campaign list returns expired.");
        Check((await service.GetCampaignByIdAsync(owner.Id, expired.Id, ct))?.Status == "expired",
            "Merchant campaign details return completed.");
        Check(await service.GetCampaignByIdAsync(owner.Id + 1, expired.Id, ct) is null,
            "Another account cannot read the campaign.");

        var expiredClick = new TrackCampaignClickRequest { CampaignId = expired.Id, ProductId = product.Id };
        var expiredImpression = new TrackCampaignImpressionRequest { CampaignId = expired.Id, ProductId = product.Id };
        Check(await service.TrackClickAsync(null, expiredClick, ct) is null &&
            await service.TrackImpressionAsync(null, expiredImpression, ct) is null,
            "Expired campaign does not accept sponsored clicks or impressions.");
        var activeClick = new TrackCampaignClickRequest { CampaignId = current.Id, ProductId = product.Id };
        var activeImpression = new TrackCampaignImpressionRequest { CampaignId = current.Id, ProductId = product.Id };
        Check(await service.TrackClickAsync(null, activeClick, ct) is not null &&
            await service.TrackImpressionAsync(null, activeImpression, ct) is not null,
            "Active campaign still accepts sponsored clicks and impressions.");

        var payment = new SePayPaymentService(db, new VipService(db), Options.Create(new SePayOptions
        {
            Mode = "test",
            BankCode = "VCB",
            AccountNumber = "0000000000",
            AccountName = "TEST ONLY",
            WebhookApiKey = new string('x', 48)
        }));
        var order = await payment.CreateCampaignPaymentAsync(owner.Id, paymentCampaign.Id, Guid.NewGuid(), ct);
        paymentCampaign.EndAt = cutoff.AddSeconds(-1);
        await db.SaveChangesAsync(ct);
        var transfer = new SePayWebhookRequest
        {
            Id = 1,
            AccountNumber = order.AccountNumber,
            TransferType = "in",
            TransferAmount = order.Amount,
            Content = order.Code
        };
        await payment.HandleWebhookAsync(transfer, ct);
        Check(await StatusAsync(paymentCampaign) == "expired", "SePay confirmation after the campaign end records payment without activation.");

        var startup = AddCampaign("Already expired at startup", "active", DateTime.UtcNow.AddSeconds(-1));
        var scheduled = AddCampaign("Scheduled expiry", "active", DateTime.UtcNow.AddSeconds(20));
        await db.SaveChangesAsync(ct);

        await using var services = new ServiceCollection()
            .AddScoped(_ => new AppDbContext(options))
            .AddScoped<ICampaignRepository, CampaignRepository>()
            .BuildServiceProvider(validateScopes: true);
        using var worker = new CampaignCompletionWorker(services.GetRequiredService<IServiceScopeFactory>(),
            NullLogger<CampaignCompletionWorker>.Instance);
        await worker.StartAsync(ct);
        try
        {
            await WaitForExpirationAsync(startup);
            Check(await StatusAsync(scheduled) == "active", "Startup sweep preserves a campaign whose period is still running.");
            Check(await StatusAsync(startup) == "expired", "Startup sweep expires a campaign already past its end.");
            await payment.HandleWebhookAsync(transfer, ct);
            Check(await StatusAsync(paymentCampaign) == "expired", "Duplicate SePay callback does not reactivate an expired campaign.");
            await WaitForExpirationAsync(scheduled);
            Check((await service.GetCampaignByIdAsync(owner.Id, scheduled.Id, ct))?.Status == "expired",
                "Periodic sweep marks the next campaign as expired without a merchant request.");
        }
        finally
        {
            await worker.StopAsync(CancellationToken.None);
        }

        Console.WriteLine("PASS: campaign completion checks on isolated local SQL Server. The test database is retained.");

        async Task WaitForExpirationAsync(Campaign campaign)
        {
            while (await StatusAsync(campaign) != "expired")
                await Task.Delay(TimeSpan.FromMilliseconds(500), ct);
        }
    }

    private static void Check(bool condition, string description)
    {
        if (!condition)
            throw new InvalidOperationException(description);
        Console.WriteLine($"PASS: {description}");
    }
}
