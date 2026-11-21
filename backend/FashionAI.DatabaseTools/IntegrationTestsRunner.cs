using FashionAI.Core.DTOs.Admin;
using FashionAI.Core.DTOs.Merchant;
using FashionAI.Core.DTOs.Vip;
using FashionAI.Core.Entities;
using FashionAI.Infrastructure.Data;
using FashionAI.Infrastructure.Repositories;
using FashionAI.Infrastructure.Services;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.DatabaseTools;

public static class IntegrationTestsRunner
{
    public static async Task RunAllTestsAsync(AppDbContext db)
    {
        Console.WriteLine("\n=================================================================");
        Console.WriteLine("STARTING BACKEND INTEGRATION TESTS ON TEST DATABASE");
        Console.WriteLine($"Target Database: {db.Database.GetDbConnection().Database}");
        Console.WriteLine("=================================================================\n");

        var passed = 0;
        var failed = 0;

        void AssertTest(string testName, bool condition, string detail)
        {
            if (condition)
            {
                Console.WriteLine($"[PASS] {testName,-45} : {detail}");
                passed++;
            }
            else
            {
                Console.WriteLine($"[FAIL] {testName,-45} : {detail}");
                failed++;
            }
        }

        // --- FIXTURE SETUP ON TEST DATABASE ---
        // Ensure test merchant user
        var merchantUser = await db.Users.FirstOrDefaultAsync(u => u.Email == "test_merchant_runner@fashionai.local");
        if (merchantUser is null)
        {
            merchantUser = new User
            {
                Username = "test_merchant_runner",
                Email = "test_merchant_runner@fashionai.local",
                PasswordHash = "dummy_hash"
            };
            db.Users.Add(merchantUser);
            await db.SaveChangesAsync();
        }

        var merchantRole = await db.Roles.FirstOrDefaultAsync(r => r.Name == "Merchant");
        if (merchantRole is not null && !await db.UserRoles.AnyAsync(ur => ur.UserId == merchantUser.Id && ur.RoleId == merchantRole.Id))
        {
            db.UserRoles.Add(new UserRole { UserId = merchantUser.Id, RoleId = merchantRole.Id });
            await db.SaveChangesAsync();
        }

        var merchantProfile = await db.Merchants.FirstOrDefaultAsync(m => m.OwnerUserId == merchantUser.Id);
        if (merchantProfile is null)
        {
            merchantProfile = new Merchant
            {
                OwnerUserId = merchantUser.Id,
                ShopName = "Test Runner Shop",
                Description = "Integration Test Shop",
                Status = "approved"
            };
            db.Merchants.Add(merchantProfile);
            await db.SaveChangesAsync();
        }

        // Ensure test admin user
        var adminUser = await db.Users.FirstOrDefaultAsync(u => u.Email == "test_admin_runner@fashionai.local");
        if (adminUser is null)
        {
            adminUser = new User
            {
                Username = "test_admin_runner",
                Email = "test_admin_runner@fashionai.local",
                PasswordHash = "dummy_hash"
            };
            db.Users.Add(adminUser);
            await db.SaveChangesAsync();
        }

        var adminRole = await db.Roles.FirstOrDefaultAsync(r => r.Name == "Admin" || r.Name == "Administrator" || r.Code == "Admin" || r.Code == "admin");
        if (adminRole is null)
        {
            adminRole = new Role { Name = "Administrator", Code = "Admin" };
            db.Roles.Add(adminRole);
            await db.SaveChangesAsync();
        }

        if (!await db.UserRoles.AnyAsync(ur => ur.UserId == adminUser.Id && ur.RoleId == adminRole.Id))
        {
            db.UserRoles.Add(new UserRole { UserId = adminUser.Id, RoleId = adminRole.Id });
            await db.SaveChangesAsync();
        }

        // Ensure regular shopper user
        var shopperUser = await db.Users.FirstOrDefaultAsync(u => u.Email == "test_shopper_runner@fashionai.local");
        if (shopperUser is null)
        {
            shopperUser = new User
            {
                Username = "test_shopper_runner",
                Email = "test_shopper_runner@fashionai.local",
                PasswordHash = "dummy_hash"
            };
            db.Users.Add(shopperUser);
            await db.SaveChangesAsync();
        }

        // =================================================================
        // TEST 1: MERCHANT PRODUCTS CRUD & OWNERSHIP
        // =================================================================
        Console.WriteLine("\n--- TEST SUITE 1: MERCHANT PRODUCTS CRUD & OWNERSHIP ---");
        var productService = new MerchantProductService(db);

        // 1.1 Create Product
        var createReq = new CreateMerchantProductRequest
        {
            Name = "Integration Test Linen Shirt",
            Sku = "SKU-IT-001",
            Price = 350000,
            Category = "Áo sơ mi",
            Style = "Minimalist",
            Marketplace = "Shopee",
            StoreUrl = "https://shopee.vn/test-shirt",
            Description = "A great linen shirt for testing.",
            ImageUrl = "https://example.com/test-shirt.jpg",
            Status = "Đang bán"
        };
        var createdProduct = await productService.CreateProductAsync(merchantUser.Id, createReq, CancellationToken.None);
        AssertTest("MerchantProduct.Create", createdProduct.Id > 0 && createdProduct.Price == 350000,
            $"Created Product #{createdProduct.Id}, Name='{createdProduct.Name}', Category='{createdProduct.Category}'");

        // 1.2 Get Product By Id
        var fetchedProduct = await productService.GetProductByIdAsync(merchantUser.Id, createdProduct.Id, CancellationToken.None);
        AssertTest("MerchantProduct.GetById", fetchedProduct != null && fetchedProduct.Sku == "SKU-IT-001",
            $"Retrieved Product #{fetchedProduct?.Id}, SKU='{fetchedProduct?.Sku}', Image='{fetchedProduct?.ImageUrl}'");

        // 1.3 List Products & Filter
        var pagedProducts = await productService.GetProductsAsync(merchantUser.Id, 1, 10, "Integration", "Đang bán", null, CancellationToken.None);
        AssertTest("MerchantProduct.ListAndSearch", pagedProducts.TotalCount > 0 && pagedProducts.Items.Any(p => p.Id == createdProduct.Id),
            $"Found {pagedProducts.TotalCount} products matching query 'Integration'");

        // 1.4 Update Product
        var updateReq = new UpdateMerchantProductRequest
        {
            Name = "Integration Test Linen Shirt (Updated)",
            Sku = "SKU-IT-001-REV",
            Price = 420000,
            Category = "Áo sơ mi",
            Style = "Smart casual",
            Marketplace = "Shopee",
            StoreUrl = "https://shopee.vn/test-shirt-updated",
            Description = "Updated description.",
            ImageUrl = "https://example.com/test-shirt-updated.jpg",
            Status = "Tạm ẩn"
        };
        var updatedProduct = await productService.UpdateProductAsync(merchantUser.Id, createdProduct.Id, updateReq, CancellationToken.None);
        AssertTest("MerchantProduct.Update", updatedProduct != null && updatedProduct.Price == 420000 && updatedProduct.Status == "Tạm ẩn",
            $"Updated Product #{createdProduct.Id}, New Price={updatedProduct?.Price}, Status='{updatedProduct?.Status}'");

        // 1.5 Data Ownership Check: Non-merchant or other user cannot access product
        var nonMerchantAccessDenied = false;
        try
        {
            await productService.GetProductsAsync(shopperUser.Id, 1, 10, null, null, null, CancellationToken.None);
        }
        catch (UnauthorizedAccessException)
        {
            nonMerchantAccessDenied = true;
        }
        AssertTest("MerchantProduct.OwnershipIsolation", nonMerchantAccessDenied,
            "Non-merchant user rejected with UnauthorizedAccessException");

        // 1.6 Delete Product
        var deleteResult = await productService.DeleteProductAsync(merchantUser.Id, createdProduct.Id, CancellationToken.None);
        var postDeleteCheck = await productService.GetProductByIdAsync(merchantUser.Id, createdProduct.Id, CancellationToken.None);
        AssertTest("MerchantProduct.Delete", deleteResult && (postDeleteCheck == null || postDeleteCheck.Status == "Tạm ẩn"),
            $"Product #{createdProduct.Id} deleted/deactivated successfully");

        // =================================================================
        // TEST 2: ADMIN REPORTS & MODERATION RESOLUTION
        // =================================================================
        Console.WriteLine("\n--- TEST SUITE 2: ADMIN REPORTS & MODERATION RESOLUTION ---");
        var reportService = new AdminReportService(db);

        // Ensure a test post to report
        var testPost = await db.Posts.FirstOrDefaultAsync(p => p.Caption.Contains("Post for Report Test"));
        if (testPost is null)
        {
            testPost = new Post
            {
                UserId = shopperUser.Id,
                Caption = "Post for Report Test #test",
                Status = "active",
                CreatedAt = DateTime.UtcNow
            };
            db.Posts.Add(testPost);
            await db.SaveChangesAsync();
        }

        // 2.1 User Creates Report
        var reportReq = new CreateReportRequest
        {
            TargetType = "post",
            TargetId = testPost.Id,
            Reason = "Vi phạm quy chuẩn cộng đồng: Nội dung spam"
        };
        var createdReport = await reportService.CreateReportAsync(shopperUser.Id, reportReq, CancellationToken.None);
        AssertTest("AdminReport.Create", createdReport.Id > 0 && createdReport.Status == "pending",
            $"Report #{createdReport.Id} created for Post #{testPost.Id}, Status='{createdReport.Status}'");

        // 2.2 Admin Lists Reports
        var pagedReports = await reportService.GetReportsAsync(adminUser.Id, 1, 10, "pending", CancellationToken.None);
        AssertTest("AdminReport.ListPending", pagedReports.TotalCount > 0 && pagedReports.Items.Any(r => r.Id == createdReport.Id),
            $"Admin retrieved {pagedReports.TotalCount} pending reports");

        // 2.3 Admin Gets Report By Id
        var fetchedReport = await reportService.GetReportByIdAsync(adminUser.Id, createdReport.Id, CancellationToken.None);
        AssertTest("AdminReport.GetById", fetchedReport != null && fetchedReport.Id == createdReport.Id,
            $"Retrieved Report #{fetchedReport?.Id}, Reporter='{fetchedReport?.ReporterName}', Subject='{fetchedReport?.Subject}'");

        // 2.4 Admin Resolves Report with Hide Post Action
        var resolveReq = new ResolveReportRequest
        {
            Status = "resolved",
            Action = "hide_post",
            Note = "Đã kiểm duyệt và xác nhận vi phạm spam, tiến hành ẩn bài."
        };
        var resolvedReport = await reportService.ResolveReportAsync(adminUser.Id, createdReport.Id, resolveReq, CancellationToken.None);
        var postAfterResolve = await db.Posts.AsNoTracking().FirstOrDefaultAsync(p => p.Id == testPost.Id);
        var modAction = await db.AdminModerationActions.AsNoTracking()
            .FirstOrDefaultAsync(m => m.ReportId == createdReport.Id);

        AssertTest("AdminReport.ResolveWithModeration",
            resolvedReport != null && resolvedReport.Status == "resolved" && postAfterResolve?.Status == "hidden" && modAction != null,
            $"Report #{createdReport.Id} resolved; Post #{testPost.Id} status='{postAfterResolve?.Status}', ModAction #{modAction?.Id} recorded");

        // 2.5 Non-admin access denied to reports
        var nonAdminReportDenied = false;
        try
        {
            await reportService.GetReportsAsync(shopperUser.Id, 1, 10, null, CancellationToken.None);
        }
        catch (UnauthorizedAccessException)
        {
            nonAdminReportDenied = true;
        }
        AssertTest("AdminReport.RoleAccessDenied", nonAdminReportDenied,
            "Non-admin user rejected from accessing admin reports with UnauthorizedAccessException");

        // =================================================================
        // TEST 3: VIP PLANS & QUOTA MANAGEMENT
        // =================================================================
        Console.WriteLine("\n--- TEST SUITE 3: VIP PLANS & QUOTA MANAGEMENT ---");
        var vipService = new VipService(db);

        // 3.1 Get VIP Plans
        var plans = await vipService.GetPlansAsync(CancellationToken.None);
        AssertTest("VipService.GetPlans", plans.Count >= 3,
            $"Retrieved {plans.Count} VIP plans: {string.Join(", ", plans.Select(p => $"{p.Name} ({p.Credits} credits)"))}");

        // 3.2 Get Initial User Quota
        var initialQuota = await vipService.GetUserQuotaAsync(shopperUser.Id, CancellationToken.None);
        AssertTest("VipService.GetUserQuota", initialQuota.QuotaBalance >= 12,
            $"User #{shopperUser.Id} initial quota balance: {initialQuota.QuotaBalance} credits, VIP Active: {initialQuota.IsVipActive}");

        // 3.3 Confirm Demo Payment
        var paymentReq = new ConfirmDemoPaymentRequest
        {
            PaymentId = Guid.NewGuid(),
            PackageId = "inspiration",
            PaymentMethod = "qr"
        };
        var paymentResp = await vipService.ConfirmDemoPaymentAsync(shopperUser.Id, paymentReq, CancellationToken.None);
        var updatedQuota = await vipService.GetUserQuotaAsync(shopperUser.Id, CancellationToken.None);
        var subscriptionExists = await db.VipSubscriptions.AnyAsync(s => s.Id == paymentResp.SubscriptionId && s.UserId == shopperUser.Id);
        var transactionExists = await db.AiCreditTransactions.AnyAsync(t => t.SubscriptionId == paymentResp.SubscriptionId);

        AssertTest("VipService.ConfirmDemoPayment",
            paymentResp.Success && subscriptionExists && transactionExists && updatedQuota.QuotaBalance == initialQuota.QuotaBalance + 30,
            $"Payment confirmed: +{paymentResp.AddedCredits} credits, New Balance={updatedQuota.QuotaBalance}, Sub #{paymentResp.SubscriptionId}, VIP Active: {updatedQuota.IsVipActive}");

        // =================================================================
        // TEST 4: MERCHANT CAMPAIGNS RETRIEVAL & METRICS
        // =================================================================
        Console.WriteLine("\n--- TEST SUITE 4: MERCHANT CAMPAIGNS RETRIEVAL & METRICS ---");
        var campaignRepo = new CampaignRepository(db);
        var campaignService = new CampaignService(campaignRepo);

        // Ensure product for campaign
        var campaignProd = await db.Products.FirstOrDefaultAsync(p => p.MerchantId == merchantProfile.Id && p.IsAvailable);
        if (campaignProd is null)
        {
            campaignProd = new Product
            {
                MerchantId = merchantProfile.Id,
                CategoryId = 1,
                Name = "Campaign Test Product",
                Price = 500000,
                IsAvailable = true,
                Status = "active"
            };
            db.Products.Add(campaignProd);
            await db.SaveChangesAsync();
        }

        // Create campaign
        var createCampaignReq = new Core.DTOs.Campaigns.CreateCampaignRequest
        {
            CampaignName = "Integration Test Campaign",
            ProductIds = [campaignProd.Id],
            StyleTagIds = [],
            StartAt = DateTime.UtcNow,
            EndAt = DateTime.UtcNow.AddDays(14),
            MaxBudget = 1000000,
            ImageUrl = "https://images.example.com/campaign.jpg",
            Caption = "Test campaign caption",
            PlacementLocation = "Thịnh hành",
            IsDraft = false
        };
        var createdCamp = await campaignService.CreateAsync(merchantUser.Id, createCampaignReq, CancellationToken.None);
        AssertTest("CampaignService.Create", createdCamp.IsSuccess && createdCamp.Campaign != null,
            $"Created Campaign #{createdCamp.Campaign?.CampaignId}, Name='{createdCamp.Campaign?.CampaignName}'");

        // Retrieve merchant campaigns
        var merchantCampaigns = await campaignService.GetMerchantCampaignsAsync(merchantUser.Id, CancellationToken.None);
        AssertTest("CampaignService.GetMerchantCampaigns",
            merchantCampaigns.Count > 0 && merchantCampaigns.Any(c => c.CampaignId == createdCamp.Campaign!.CampaignId),
            $"Merchant #{merchantProfile.Id} retrieved {merchantCampaigns.Count} campaigns");

        // Retrieve single campaign by ID
        var singleCamp = await campaignService.GetCampaignByIdAsync(merchantUser.Id, createdCamp.Campaign!.CampaignId, CancellationToken.None);
        AssertTest("CampaignService.GetById",
            singleCamp != null && singleCamp.CampaignId == createdCamp.Campaign!.CampaignId,
            $"Retrieved Campaign #{singleCamp?.CampaignId}, Budget={singleCamp?.MaxBudget:N0} VND, CTR={singleCamp?.CTR}%");

        // Data Isolation: Non-merchant gets empty/null
        var shopperCampaigns = await campaignService.GetMerchantCampaignsAsync(shopperUser.Id, CancellationToken.None);
        var shopperCampDetail = await campaignService.GetCampaignByIdAsync(shopperUser.Id, createdCamp.Campaign!.CampaignId, CancellationToken.None);
        AssertTest("CampaignService.OwnershipIsolation",
            shopperCampaigns.Count == 0 && shopperCampDetail == null,
            "Non-merchant user cannot view or retrieve other merchant's campaigns");

        // =================================================================
        // SUMMARY
        // =================================================================
        Console.WriteLine("\n=================================================================");
        Console.WriteLine($"INTEGRATION TESTS SUMMARY: {passed} PASSED | {failed} FAILED | 0 NOT RUN");
        Console.WriteLine("=================================================================\n");

        if (failed > 0)
        {
            throw new InvalidOperationException($"Integration tests failed: {failed} errors.");
        }
    }
}
