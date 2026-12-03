using FashionAI.API;
using FashionAI.Core.Catalog;
using FashionAI.Infrastructure.Catalog;
using Microsoft.AspNetCore.RateLimiting;
using Microsoft.AspNetCore.DataProtection;
using System.IdentityModel.Tokens.Jwt;
using AccountResponse = FashionAI.Core.DTOs.ApiResponse<object>;
using FashionAI.API.Authorization;
using FashionAI.API.Filters;
using FashionAI.API.Json;
using FashionAI.Infrastructure.Data;
using Microsoft.AspNetCore.Diagnostics;
using FashionAI.Core.DTOs;
using FashionAI.Core.Interfaces;
using FashionAI.Core.Contracts.ProductTrends;
using FashionAI.Infrastructure.Repositories;
using FashionAI.Infrastructure.Services;
using FashionAI.API.Middleware;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.IdentityModel.Tokens;
using System.Text;
using System.Text.Json;
using System.Security.Claims;
using System.Globalization;
using System.Threading.RateLimiting;
using FashionAI.Core.Abstractions;

var builder = WebApplication.CreateBuilder(args);

// The local development process may not have permission to write to the
// Windows Event Log. Keep API errors as HTTP responses instead of allowing
// the EventLog provider to throw while logging an underlying database error.
if (builder.Environment.IsDevelopment())
{
    builder.Logging.ClearProviders();
    builder.Logging.AddConsole();
    builder.Services.AddDataProtection().UseEphemeralDataProtectionProvider();
}

builder.Services.AddOpenApi();
builder.Services.AddHealthChecks();
builder.Services
    .AddControllers(options => options.Filters.Add<ApiResponseActionFilter>())
    .AddJsonOptions(options =>
    {
        options.JsonSerializerOptions.Converters.Add(new UtcDateTimeJsonConverter());
    });
builder.Services.ConfigureHttpJsonOptions(options =>
{
    options.SerializerOptions.Converters.Add(new UtcDateTimeJsonConverter());
});
builder.Services.Configure<ApiBehaviorOptions>(options =>
{
    options.InvalidModelStateResponseFactory = context =>
    {
        var errors = context.ModelState
            .Where(entry => entry.Value is { Errors.Count: > 0 })
            .ToDictionary(
                entry => entry.Key,
                entry => entry.Value!.Errors
                    .Select(error => string.IsNullOrWhiteSpace(error.ErrorMessage) ? "Giá trị không hợp lệ." : error.ErrorMessage)
                    .ToArray());
        return new BadRequestObjectResult(AccountResponse.Fail("Vui lòng kiểm tra lại dữ liệu gửi lên.", errors));
    };
});
builder.Services.AddScoped<IMerchantMarketingAnalyticsRepository, MerchantMarketingAnalyticsRepository>();
builder.Services.AddScoped<IMerchantMarketingAnalyticsService, MerchantMarketingAnalyticsService>();
builder.Services.AddScoped<IAdminAccountManagementRepository, AdminAccountManagementRepository>();
builder.Services.AddScoped<IAdminAccountManagementService, AdminAccountManagementService>();
builder.Services.AddScoped<IAdminFinancialAnalyticsRepository, AdminFinancialAnalyticsRepository>();
builder.Services.AddScoped<IAdminFinancialAnalyticsService, AdminFinancialAnalyticsService>();
var connectionString = builder.Configuration.GetConnectionString("DefaultConnection");
builder.Services.AddDbContext<AppDbContext>(options => options.UseSqlServer(connectionString));
builder.Services.AddScoped<ICatalogProductService>(sp =>
    new CatalogProductService(
        sp.GetRequiredService<AppDbContext>(),
        sp.GetRequiredService<IWebHostEnvironment>().ContentRootPath));
builder.Services.AddScoped<ICatalogExperienceService, CatalogExperienceService>();
builder.Services.AddScoped<ICategoryService, CategoryService>();
builder.Services.AddScoped<IRecommendationExclusionService, RecommendationExclusionService>();
builder.Services.AddScoped<RecommendationProductService>();
builder.Services.AddScoped<IRecommendationProductService>(sp => sp.GetRequiredService<RecommendationProductService>());
builder.Services.AddScoped<IAiHistoryService, AiHistoryService>();
builder.Services.AddScoped<ISavedOutfitService, SavedOutfitService>();
builder.Services.AddScoped<IAiFeedbackService, AiFeedbackService>();
// Compose supplies ai-service DNS. The localhost default remains useful only
// when the API itself is deliberately run outside Docker.
var aiBaseUri = new Uri((builder.Configuration["AiService:BaseUrl"] ?? "http://ai-service:8000").TrimEnd('/') + "/");

builder.Services.AddHttpClient<IProductTrendService, ProductTrendService>(client =>
{
    client.BaseAddress = aiBaseUri;
    client.Timeout = TimeSpan.FromSeconds(60);
});
builder.Services.AddHttpClient<IPostModerationClient, PostModerationClient>(client =>
{
    client.BaseAddress = aiBaseUri;
    client.Timeout = TimeSpan.FromSeconds(45);
});
builder.Services.AddScoped<IRecommendationFeedbackRanking, RecommendationFeedbackRanking>();
builder.Services.AddScoped<IAdminDashboardService, AdminDashboardService>();

// Register AI Recommendation Service with typed HttpClient
builder.Services.AddHttpClient<IAiRecommendationService, AiRecommendationService>(client =>
{
    client.BaseAddress = aiBaseUri;
    client.Timeout = TimeSpan.FromSeconds(150);
});
builder.Services.AddHttpClient<FashionAI.Core.Contracts.Catalog.IHmCatalogImageService, HmCatalogImageService>(client =>
{
    client.BaseAddress = aiBaseUri;
    client.Timeout = TimeSpan.FromSeconds(15);
}).ConfigurePrimaryHttpMessageHandler(() => new SocketsHttpHandler { AllowAutoRedirect = false });

builder.Services.AddScoped<IAuthRepository, AuthRepository>();
builder.Services.AddSingleton<IGoogleIdentityVerifier, GoogleIdentityVerifier>();
builder.Services.AddScoped<IIdentityOnboardingService, IdentityOnboardingService>();
builder.Services.AddScoped<IMerchantSupportService, MerchantSupportService>();
builder.Services.AddScoped<IAccountManagementRepository, AccountManagementRepository>();
builder.Services.AddScoped<IFashionProfileRepository, FashionProfileRepository>();
builder.Services.AddScoped<IMasterDataRepository, MasterDataRepository>();
builder.Services.AddScoped<IAuthService, AuthService>();
builder.Services.AddScoped<IAccountManagementService, AccountManagementService>();
builder.Services.AddScoped<IFashionProfileService, FashionProfileService>();
builder.Services.AddScoped<ICampaignRepository, CampaignRepository>();
builder.Services.AddScoped<ICampaignService, CampaignService>();
builder.Services.AddHostedService<CampaignCompletionWorker>();
builder.Services.AddScoped<ICampaignImageStorage, CampaignImageStorage>();
builder.Services.AddScoped<IPostService, PostService>();
builder.Services.AddScoped<IEngagementService, EngagementService>();
builder.Services.AddScoped<IAdminPostService, AdminPostService>();
builder.Services.AddScoped<IMerchantProductService, MerchantProductService>();
builder.Services.AddScoped<IAdminReportService, AdminReportService>();
builder.Services.AddScoped<IVipService, VipService>();
builder.Services.Configure<SePayOptions>(builder.Configuration.GetSection("SePay"));
builder.Services.AddScoped<IPaymentService, SePayPaymentService>();
builder.Services.AddHttpClient<ISePayTransactionReader, SePayTransactionReader>(client =>
    client.Timeout = TimeSpan.FromSeconds(15))
    .ConfigurePrimaryHttpMessageHandler(() => new HttpClientHandler { AllowAutoRedirect = false });
builder.Services.AddScoped<IPaymentReconciliationService, PaymentReconciliationService>();
builder.Services.AddScoped<IPasswordResetService, PasswordResetService>();
builder.Services.AddScoped<IPasswordResetEmailSender, SmtpPasswordResetEmailSender>();
builder.Services.AddScoped<IRegistrationOtpEmailSender, SmtpPasswordResetEmailSender>();
builder.Services.AddSingleton<RegistrationEmailOtpStore>();
builder.Services.AddScoped<IRegistrationEmailOtpService, RegistrationEmailOtpService>();
builder.Services.AddSingleton<PasswordResetEmailQueue>();
builder.Services.AddSingleton<IPasswordResetEmailQueue>(services => services.GetRequiredService<PasswordResetEmailQueue>());
builder.Services.AddHostedService(services => services.GetRequiredService<PasswordResetEmailQueue>());
builder.Services.AddRateLimiter(options =>
{
    options.RejectionStatusCode = StatusCodes.Status429TooManyRequests;
    static RateLimitPartition<string> PerIpWindow(HttpContext context, int permitLimit, TimeSpan window) =>
        RateLimitPartition.GetFixedWindowLimiter(
            context.Connection.RemoteIpAddress?.ToString() ?? "unknown",
            _ => new FixedWindowRateLimiterOptions
            {
                PermitLimit = permitLimit,
                Window = window,
                QueueLimit = 0,
                AutoReplenishment = true
            });

    options.AddPolicy("login", context => PerIpWindow(context, 20, TimeSpan.FromMinutes(5)));
    options.AddPolicy("refresh", context => PerIpWindow(context, 30, TimeSpan.FromMinutes(5)));
    options.AddPolicy("logout", context => PerIpWindow(context, 30, TimeSpan.FromMinutes(5)));
    options.AddPolicy("google-login", context => PerIpWindow(context, 20, TimeSpan.FromMinutes(5)));
    options.AddPolicy("forgot-password", context => PerIpWindow(context, 5, TimeSpan.FromMinutes(15)));
    options.AddPolicy("register-otp", context => PerIpWindow(context, 10, TimeSpan.FromMinutes(15)));
    options.AddPolicy("payment-reconciliation", context => PerIpWindow(context, 3, TimeSpan.FromMinutes(1)));
    options.OnRejected = async (context, cancellationToken) =>
    {
        context.HttpContext.Response.StatusCode = StatusCodes.Status429TooManyRequests;
        context.HttpContext.Response.ContentType = "application/json";
        var policy = context.HttpContext.GetEndpoint()?.Metadata.GetMetadata<EnableRateLimitingAttribute>()?.PolicyName;
        var message = policy switch
        {
            "forgot-password" => "Bạn đã yêu cầu đặt lại mật khẩu quá nhiều lần. Vui lòng thử lại sau ít phút.",
            "register-otp" => "Bạn đã yêu cầu gửi hoặc xác minh mã OTP quá nhiều lần. Vui lòng thử lại sau ít phút.",
            "login" or "google-login" => "Thử đăng nhập quá nhiều lần. Vui lòng chờ ít phút rồi thử lại.",
            "refresh" or "logout" => "Thao tác phiên đăng nhập quá nhanh. Vui lòng thử lại sau ít phút.",
            "payment-reconciliation" => "Bạn đối soát thanh toán quá nhanh. Vui lòng thử lại sau một phút.",
            _ => "Bạn gửi quá nhiều yêu cầu. Vui lòng thử lại sau ít phút."
        };
        await context.HttpContext.Response.WriteAsJsonAsync(
            FashionAI.Core.DTOs.ApiResponse<object>.Fail(message, "Rate limited."),
            cancellationToken);
    };
});
// Accept both teams' configuration keys while issuing and validating one token contract.
builder.Services.AddScoped<IMasterDataService, MasterDataService>();
var jwtSecret = builder.Configuration["Auth:JwtSecret"];
if (string.IsNullOrWhiteSpace(jwtSecret))
    jwtSecret = builder.Configuration["Jwt:SigningKey"];
if (string.IsNullOrWhiteSpace(jwtSecret) || Encoding.UTF8.GetByteCount(jwtSecret) < 32)
{
    throw new InvalidOperationException("Auth:JwtSecret must be configured with at least 32 bytes.");
}

var jwtIssuer = builder.Configuration["Auth:Issuer"] ?? "FashionAI";
var jwtAudience = builder.Configuration["Auth:Audience"] ?? "FashionAI.Client";
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.MapInboundClaims = false;
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidIssuer = jwtIssuer,
            ValidateAudience = true,
            ValidAudience = jwtAudience,
            ValidateIssuerSigningKey = true,
            IssuerSigningKey = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(jwtSecret)),
            ValidateLifetime = true,
            RoleClaimType = "Role",
            NameClaimType = "Email",
            ClockSkew = TimeSpan.FromMinutes(1)
        };
        options.Events = new JwtBearerEvents
        {
            OnTokenValidated = async context =>
            {
                if (context.Principal?.FindFirst("token_type")?.Value != "access")
                {
                    context.Fail("Invalid access token.");
                    return;
                }

                var email = context.Principal.FindFirst("Email")?.Value;
                var role = context.Principal.FindFirst("Role")?.Value;
                if (string.IsNullOrWhiteSpace(email) || role is not ("Shopper" or "Merchant" or "Admin"))
                {
                    context.Fail("The token must contain valid Email and Role claims.");
                    return;
                }

                var userIdValue = context.Principal.FindFirst("UserId")?.Value;
                var sessionIdValue = context.Principal.FindFirst("SessionId")?.Value;
                if (!Guid.TryParse(userIdValue, out var userId) || !Guid.TryParse(sessionIdValue, out var sessionId))
                {
                    context.Fail("Invalid access token.");
                    return;
                }

                var accountRepository = context.HttpContext.RequestServices.GetRequiredService<IAccountManagementRepository>();
                if (!await accountRepository.IsSessionActiveAsync(userId, sessionId, context.HttpContext.RequestAborted))
                {
                    context.Fail("Session is no longer active.");
                    return;
                }

                // Account APIs expose PublicId (GUID); AI features use the numeric database ID.
                var user = await accountRepository.FindUserByPublicIdAsync(userId, context.HttpContext.RequestAborted);
                if (user is null || context.Principal.Identity is not ClaimsIdentity identity)
                {
                    context.Fail("Invalid account identity.");
                    return;
                }

                if (role == "Merchant")
                {
                    var db = context.HttpContext.RequestServices.GetRequiredService<AppDbContext>();
                    var approved = await db.UserRoles.AnyAsync(ur => ur.UserId == user.Id && ur.Role.Code == "Merchant"
                        && db.Merchants.Any(m => m.OwnerUserId == ur.UserId && (m.Status == "verified" || m.Status == "active")),
                        context.HttpContext.RequestAborted);
                    if (!approved)
                    {
                        context.Fail("Merchant access is no longer active.");
                        return;
                    }
                }

                foreach (var claim in identity.FindAll("user_id").ToArray())
                    identity.RemoveClaim(claim);
                identity.AddClaim(new Claim("user_id", user.Id.ToString(CultureInfo.InvariantCulture)));
            },
            OnChallenge = async context =>
            {
                context.HandleResponse();
                context.Response.StatusCode = StatusCodes.Status401Unauthorized;
                await context.Response.WriteAsJsonAsync(AccountResponse.Fail("Bạn cần đăng nhập lại để tiếp tục."));
            },
            OnForbidden = async context =>
            {
                context.Response.StatusCode = StatusCodes.Status403Forbidden;
                await context.Response.WriteAsJsonAsync(AccountResponse.Fail("Bạn không có quyền thực hiện thao tác này."));
            }
        };
    });
builder.Services.AddAuthorization();
builder.Services.AddCors(options =>
{
    var configuredOrigin = builder.Configuration["Frontend:Origin"] ?? "http://localhost:3000";
    var origins = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { configuredOrigin };
    if (builder.Environment.IsDevelopment())
    {
        foreach (var devOrigin in new[]
        {
            "http://localhost:3000", "http://127.0.0.1:3000",
            "http://localhost:3001", "http://127.0.0.1:3001",
            "http://localhost:3002", "http://127.0.0.1:3002",
            "http://localhost:5173", "http://127.0.0.1:5173",
            // Dedicated local Vite test server used with the rehearsal database.
            "http://localhost:5174", "http://127.0.0.1:5174"
        })
        {
            origins.Add(devOrigin);
        }
    }

    options.AddPolicy("Frontend", policy => policy
        .WithOrigins(origins.ToArray())
        .AllowAnyHeader()
        .AllowAnyMethod()
        .WithExposedHeaders("X-Analysis-Request-Id"));
});

var app = builder.Build();

// An explicit, guarded marker lets the acceptance runner refuse writes to any other database.
if (builder.Configuration.GetValue<bool>("Testing:Enabled"))
{
    var testConnection = new Microsoft.Data.SqlClient.SqlConnectionStringBuilder(connectionString);
    if (!app.Environment.IsDevelopment() ||
        !System.Text.RegularExpressions.Regex.IsMatch(testConnection.InitialCatalog, "^fashionai_test_[a-zA-Z0-9_]+$") ||
        !new[] { @"lpc:.\SQLEXPRESS", @".\SQLEXPRESS", "localhost,1433", "127.0.0.1,1433" }.Contains(testConnection.DataSource, StringComparer.OrdinalIgnoreCase))
        throw new InvalidOperationException("Testing mode requires a separate local fashionai_test_* database in Development.");
    app.Use(async (context, next) =>
    {
        context.Response.Headers["X-FashionAI-Test-Database"] = testConnection.InitialCatalog;
        await next(context);
    });
}

app.UseMiddleware<ApiExceptionMiddleware>();

if (app.Environment.IsDevelopment())
{
    app.MapOpenApi();
}

app.UseCors("Frontend");

var uploadsPath = Path.Combine(app.Environment.ContentRootPath, "uploads");
Directory.CreateDirectory(Path.Combine(uploadsPath, "posts"));
Directory.CreateDirectory(Path.Combine(uploadsPath, "avatars"));
Directory.CreateDirectory(Path.Combine(uploadsPath, "products"));

// Expose only public upload directories. Private analysis photos are served by
// the authenticated history endpoint after checking their owner.
foreach (var publicDirectory in new[] { "posts", "avatars", "products", "campaigns" })
{
    var publicPath = Path.Combine(uploadsPath, publicDirectory);
    Directory.CreateDirectory(publicPath);
    app.UseStaticFiles(new StaticFileOptions
    {
        FileProvider = new Microsoft.Extensions.FileProviders.PhysicalFileProvider(publicPath),
        RequestPath = $"/uploads/{publicDirectory}"
    });
}

app.UseAuthentication();
app.UseAuthorization();
app.UseRateLimiter();
app.MapHealthChecks("/api/v1/health");
app.MapControllers();
app.MapFallback(async context =>
{
    context.Response.StatusCode = StatusCodes.Status404NotFound;
    await context.Response.WriteAsJsonAsync(
        FashionAI.Core.DTOs.ApiResponse<object>.Fail("Resource not found.", ["No API endpoint matches this request."]),
        JsonSerializerOptions.Web);
});

app.Run();

public partial class Program { }
