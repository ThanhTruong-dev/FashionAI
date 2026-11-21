using FashionAI.Core.Entities;
using FashionAI.Infrastructure.Data;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Storage;

namespace FashionAI.DatabaseTools;

internal static class RecommendationChecks
{
    public static async Task RunAsync(AppDbContext db)
    {
        var before = await RowCountsAsync(db);
        await using (var transaction = await db.Database.BeginTransactionAsync())
        {
            try
            {
                await db.Database.ExecuteSqlRawAsync("SET XACT_ABORT OFF;");
                var suffix = Guid.NewGuid().ToString("N");
                var user = new User { Username = $"schema-{suffix[..24]}", Email = $"schema-{suffix}@example.invalid", PasswordHash = "test-only-not-a-password" };
                var otherUser = new User { Username = $"other-{suffix[..24]}", Email = $"other-{suffix}@example.invalid", PasswordHash = "test-only-not-a-password" };
                var role = new Role { Code = suffix, Name = "Schema verification" };
                var style = new Style { Name = suffix };
                var occasion = new Occasion { DisplayName = $"Schema verification {suffix[..8]}", Code = $"verify-{suffix[..8]}", DisplayOrder = int.MaxValue, IsActive = false };
                var profile = new FashionProfile { User = user, BodyShape = "rectangle", BudgetMin = 0, BudgetMax = 1000000 };
                var merchant = new Merchant { OwnerUser = user, ShopName = "Schema verification" };
                var category = new ProductCategory { Name = suffix };
                var product = new Product { Merchant = merchant, Category = category, Name = "Internal product", Price = 150000, ExternalUrl = "https://example.invalid/internal", Style = style, StyleTagsJson = "[\"casual\"]" };
                var external = new ExternalProduct { Source = "test", SourceProductCode = suffix, Category = category, Name = "External product", Price = 200000, ProductUrl = "https://example.invalid/external", Style = style };
                var request = new AiAnalysisRequest { User = user, ImagePath = "/test/never-persisted.png" };
                var run = new AiRecommendationRun { Request = request, ModelVersion = "schema-test" };
                var otherRun = new AiRecommendationRun { Request = request, ModelVersion = "schema-test" };
                var bothTargetsRun = new AiRecommendationRun { Request = request, ModelVersion = "schema-test" };
                var internalItem = new AiRecommendationItem { Run = run, Product = product, Rank = 1, Score = 0.9m };
                var externalItem = new AiRecommendationItem { Run = run, ExternalProduct = external, ExternalProductCode = suffix, Rank = 2, Score = 0.8m };
                var post = new Post { User = user, Caption = "Schema verification" };
                var comment = new Comment { Post = post, User = user, Content = "Schema verification" };
                var postImage = new PostImage { Post = post, ImageUrl = "https://example.invalid/post.png", SortOrder = 0 };
                var hashtag = new Hashtag { Name = suffix };
                var report = new Report { Reporter = otherUser, Post = post, Reason = "Schema verification" };
                var plan = new VipPlan { Name = "Schema verification", CreditsPerPeriod = 10, DurationDays = 30, DemoPrice = 0 };
                var subscription = new VipSubscription { User = user, Plan = plan, StartsAt = DateTime.UtcNow, EndsAt = DateTime.UtcNow.AddDays(30) };
                var campaign = new Campaign
                {
                    Merchant = merchant,
                    Name = "Schema verification",
                    StartAt = DateTime.UtcNow,
                    EndAt = DateTime.UtcNow.AddDays(7),
                    PlacementLocation = "feed",
                    MaxBudget = 100000,
                    ImageUrl = "https://example.invalid/campaign.png",
                    Caption = "Schema verification"
                };
                var impression = new CampaignImpression { Campaign = campaign, Product = product, User = user };
                var session = new UserSession
                {
                    User = user,
                    DeviceName = "Schema verification",
                    Browser = "Test",
                    OperatingSystem = "Test",
                    Location = "Local",
                    IpAddress = "127.0.0.1",
                    ExpiresAt = DateTime.UtcNow.AddMinutes(10)
                };
                var look = new CatalogLook
                {
                    Title = "Schema verification",
                    Caption = "Rolled-back catalog fixture",
                    ImageUrl = "https://example.invalid/look.png",
                    AuthorId = user.PublicId.ToString()
                };
                var supportTicket = new MerchantSupportTicket { Merchant = merchant, Subject = "Schema verification" };
                var supportMessage = new MerchantSupportMessage { Ticket = supportTicket, SenderUser = user, Content = "Rolled-back support fixture" };

                db.AddRange(user, otherUser, role, style, occasion, profile, merchant, category, product, external, request, run, otherRun, bothTargetsRun,
                    internalItem, externalItem, post, comment, hashtag, report, plan, subscription, campaign, impression,
                    look,
                    new CatalogLookPin { Look = look, Product = product, X = 0.5m, Y = 0.5m },
                    // Id=0 requests a generated key; never reuse or modify the seeded Id=1 settings.
                    new CatalogStoreSettings { Id = 0, StoreName = $"Schema verification {suffix[..8]}" },
                    new ExternalLogin { User = user, Provider = "Google", Subject = suffix },
                    new MerchantAgreement
                    {
                        Merchant = merchant, User = user, Version = $"verify-{suffix[..8]}", LegalName = "Schema verification",
                        ContactPhone = "0000000000", ContractText = "Rolled-back agreement fixture", ContractSha256 = new string('0', 64),
                        AcceptedAt = DateTime.UtcNow, AcceptedIp = "127.0.0.1"
                    },
                    supportTicket, supportMessage,
                    new UserRole { User = user, Role = role },
                    new UserProfile { User = user, DisplayName = "Schema verification" },
                    new PasswordResetToken { User = user, TokenHash = suffix, ExpiresAt = DateTime.UtcNow.AddMinutes(10) },
                    new FashionProfileStyle { FashionProfile = profile, Style = style },
                    new Follow { Follower = otherUser, Following = user },
                    new PostProduct { Post = post, Product = product },
                    new PostSave { Post = post, User = user },
                    new PostLike { Post = post, User = user },
                    new CommentLike { Comment = comment, User = user },
                    postImage,
                    new PostHashtag { Post = post, Hashtag = hashtag },
                    new ProductImage { Product = product, ImageUrl = "https://example.invalid/product.png", SortOrder = 0 },
                    new CampaignProduct { Campaign = campaign, Product = product },
                    new CampaignStyleTag { Campaign = campaign, Style = style },
                    new CampaignClick { Campaign = campaign, Product = product, User = user, Impression = impression },
                    new AiCreditTransaction { User = user, Subscription = subscription, Request = request, CreditChange = -1, Reason = "Schema verification" },
                    new SavedOutfit { User = user, Run = run, ItemsSnapshotJson = "[]" },
                    new AdminModerationAction { AdminUser = user, Report = report, Post = post, TargetUser = otherUser, Merchant = merchant, Action = "review", Reason = "Schema verification" },
                    session);
                await db.SaveChangesAsync();

                db.AddRange(new DataExportRequest { UserId = user.Id }, new AccountDeletionRequest { UserId = user.Id },
                    new MerchantSupportRead { Ticket = supportTicket, User = user, LastReadMessageId = supportMessage.Id });
                await db.SaveChangesAsync();

                var invalidRatingItem = new AiRecommendationItem { Run = otherRun, Product = product, Rank = 1, Score = 0.7m };
                db.AiRecommendationItems.Add(invalidRatingItem);
                await db.SaveChangesAsync();

                db.PostProductTags.Add(new PostProductTag { PostId = post.Id, PostImageId = postImage.Id, ProductId = product.Id, PositionX = 0.5m, PositionY = 0.5m });
                await db.SaveChangesAsync();

                product.Name = "Updated internal product";
                product.UpdatedAt = DateTime.UnixEpoch;
                await db.SaveChangesAsync();
                var updatedProduct = await db.Products.AsNoTracking().SingleAsync(p => p.Id == product.Id);
                SchemaVerification.Require(updatedProduct.Name == product.Name && updatedProduct.UpdatedAt > DateTime.UtcNow.AddMinutes(-1),
                    "Async product update/timestamp did not round trip.");
                external.Name = "Updated external product";
                external.UpdatedAt = DateTime.UnixEpoch;
                db.SaveChanges();
                var updatedExternal = await db.ExternalProducts.AsNoTracking().SingleAsync(p => p.Id == external.Id);
                SchemaVerification.Require(updatedExternal.Name == external.Name && updatedExternal.UpdatedAt > DateTime.UtcNow.AddMinutes(-1),
                    "Sync external product update/timestamp did not round trip.");

                var temporaryEvent = new AiRecommendationEvent { RunId = run.Id, EventType = "impression" };
                db.Add(temporaryEvent);
                await db.SaveChangesAsync();
                db.Remove(temporaryEvent);
                await db.SaveChangesAsync();
                SchemaVerification.Require(!await db.AiRecommendationEvents.AnyAsync(e => e.Id == temporaryEvent.Id),
                    "Recommendation event deletion did not round trip.");
                // Item's composite alternate key is now materialized for feedback/event FKs.
                db.AddRange(
                    new AiFeedback { UserId = user.Id, RunId = run.Id, ItemId = internalItem.Id, Rating = 5 },
                    new AiFeedback { UserId = user.Id, RunId = run.Id, ItemId = externalItem.Id, Rating = 4 },
                    new AiRecommendationEvent { UserId = user.Id, RunId = run.Id, ItemId = internalItem.Id, EventType = "click" },
                    new AiRecommendationEvent { UserId = user.Id, RunId = run.Id, ItemId = externalItem.Id, EventType = "save" });
                await db.SaveChangesAsync();

                SchemaVerification.Require(await db.AiRecommendationItems.AsNoTracking().Where(i => i.RunId == run.Id && i.Product != null).CountAsync() == 1,
                    "Internal recommendation did not round trip.");
                SchemaVerification.Require(await db.AiRecommendationItems.AsNoTracking().Where(i => i.RunId == run.Id && i.ExternalProduct != null).CountAsync() == 1,
                    "External recommendation did not round trip.");
                SchemaVerification.Require(await db.CatalogLookPins.AsNoTracking().AnyAsync(pin => pin.LookId == look.Id && pin.ProductId == product.Id && pin.X == 0.5m && pin.Y == 0.5m),
                    "Catalog look/product pin did not round trip.");
                SchemaVerification.Require(await db.MerchantSupportReads.AsNoTracking().AnyAsync(read => read.TicketId == supportTicket.Id && read.UserId == user.Id && read.LastReadMessageId == supportMessage.Id),
                    "Merchant support message/read did not round trip.");
                SchemaVerification.Require(await RowCountsAsync(db) is var during &&
                    during.All(row => row.Value > before[row.Key]), "The insert graph did not exercise all specified tables.");

                var count = 0;
                async Task Reject(string sql, int error, string label)
                {
                    // DbCommand preserves JSON braces verbatim; ExecuteSqlRaw applies composite formatting.
                    await using var rejectedCommand = db.Database.GetDbConnection().CreateCommand();
                    rejectedCommand.CommandText = sql;
                    rejectedCommand.Transaction = transaction.GetDbTransaction();
                    try { await rejectedCommand.ExecuteNonQueryAsync(); }
                    catch (SqlException ex) when (ex.Number == error)
                    {
                        Console.WriteLine($"PASS: rejected {label} (SQL {error})");
                        count++;
                        return;
                    }
                    throw new InvalidOperationException($"Expected SQL {error}: {label}");
                }
                await Reject($"INSERT dbo.ai_recommendation_items (run_id,rank,score) VALUES ({run.Id},3,0.5)", 547, "item without product target");
                await Reject($"INSERT dbo.ai_recommendation_items (run_id,product_id,external_product_id,rank,score) VALUES ({bothTargetsRun.Id},{product.Id},{external.Id},3,0.5)", 547, "item with both product targets");
                await Reject($"INSERT dbo.ai_recommendation_items (run_id,product_id,rank,score) VALUES ({run.Id},-1,3,0.5)", 547, "orphan product FK");
                await Reject($"INSERT dbo.ai_recommendation_items (run_id,external_product_id,rank,score) VALUES ({otherRun.Id},{external.Id},0,0.5)", 547, "nonpositive rank");
                await Reject($"UPDATE dbo.ai_recommendation_items SET rank=1 WHERE id={externalItem.Id}", 2601, "duplicate rank in run");
                await Reject($"INSERT dbo.ai_recommendation_items (run_id,external_product_id,rank,score) VALUES ({run.Id},{external.Id},3,0.5)", 2601, "repeated external product in run");
                await Reject($"INSERT dbo.ai_recommendation_items (run_id,product_id,rank,score) VALUES ({run.Id},{product.Id},3,0.5)", 2601, "repeated internal product in run");
                await Reject($"UPDATE dbo.external_products SET source_product_code = NULL WHERE id={external.Id}", 515, "external product without source identity");
                await Reject($"UPDATE dbo.products SET style_tags_json=N'invalid-json' WHERE id={product.Id}", 547, "invalid product JSON");
                await Reject($"INSERT dbo.ai_feedback (user_id,run_id,item_id,rating) VALUES ({user.Id},{otherRun.Id},{internalItem.Id},5)", 547, "feedback item from another run");
                await Reject($"INSERT dbo.ai_feedback (user_id,run_id,item_id,rating) VALUES ({user.Id},{otherRun.Id},{invalidRatingItem.Id},6)", 547, "rating outside 1..5");
                await Reject($"INSERT dbo.ai_recommendation_events (run_id,item_id,event_type,metadata_json) VALUES ({otherRun.Id},{internalItem.Id},N'click',N'{{}}')", 547, "event item from another run");
                await Reject($"INSERT dbo.ai_recommendation_events (run_id,event_type,metadata_json) VALUES ({run.Id},N'unknown',N'{{}}')", 547, "unsupported event type");
                await Reject($"INSERT dbo.ai_recommendation_events (run_id,event_type,metadata_json) VALUES ({run.Id},N'click',N'{{}}')", 547, "click without item");
                await Reject($"INSERT dbo.follows (follower_id,following_id) VALUES ({user.Id},{user.Id})", 547, "self follow");
                await Reject($"INSERT dbo.reports (reporter_id,reason,status) VALUES ({user.Id},N'test',N'pending')", 547, "report without target");
                await Reject($"DELETE FROM dbo.products WHERE id={product.Id}", 547, "deletion of referenced product");
                Console.WriteLine($"PASS: CRUD graph across all specified tables, internal/external recommendation round trips, {count} rejected invalid writes.");
            }
            finally
            {
                await transaction.RollbackAsync();
                db.ChangeTracker.Clear();
            }
        }
        var after = await RowCountsAsync(db);
        SchemaVerification.Require(before.All(pair => after[pair.Key] == pair.Value), "Verification left test data behind.");
        Console.WriteLine("PASS: row counts in all specified business tables unchanged after rollback.");
    }

    private static async Task<Dictionary<string, long>> RowCountsAsync(AppDbContext db)
    {
        var result = new Dictionary<string, long>();
        foreach (var name in SchemaVerification.ExpectedTables)
        {
            var rows = await SchemaVerification.ReadSetAsync(db, $"SELECT COUNT_BIG(*) FROM [dbo].{DevelopmentDatabase.Quote(name)}");
            result.Add(name, long.Parse(rows.Single()));
        }
        return result;
    }
}
