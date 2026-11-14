using FashionAI.API;
using FashionAI.Core.Catalog;
using FashionAI.Infrastructure.Catalog;
using Microsoft.AspNetCore.RateLimiting;
using System.IdentityModel.Tokens.Jwt;
using AccountResponse = FashionAI.Core.DTOs.ApiResponse<object>;
using FashionAI.API.Authorization;
using FashionAI.API.Filters;
using FashionAI.Infrastructure.Data;
using Microsoft.AspNetCore.Diagnostics;
using FashionAI.Core.DTOs;
using FashionAI.Core.Interfaces;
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

builder.Services.AddOpenApi();
builder.Services.AddRateLimiter(options =>
{
    options.AddFixedWindowLimiter("login", limiter =>
    {
        limiter.PermitLimit = 10;
        limiter.Window = TimeSpan.FromMinutes(1);
        limiter.QueueLimit = 0;
    });
    options.OnRejected = async (context, ct) =>
    {
        context.HttpContext.Response.StatusCode = 429;
        await context.HttpContext.Response.WriteAsJsonAsync(new FashionAI.Core.Catalog.ApiResponse<object>(false, "Thử đăng nhập quá nhiều lần. Vui lòng chờ một phút.", null, ["Rate limited"]), ct);
    };
});
builder.Services.AddHealthChecks();
builder.Services.AddControllers(options => options.Filters.Add<ApiResponseActionFilter>());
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
if (string.IsNullOrWhiteSpace(connectionString))
{
    //throw new InvalidOperationException("ConnectionStrings:DefaultConnection is required.");
}

builder.Services.AddDbContext<AppDbContext>(options => options.UseSqlServer(connectionString));
var catalogConnectionString = builder.Configuration.GetConnectionString("CatalogConnection") ?? connectionString;
builder.Services.AddDbContext<CatalogDbContext>(options => options.UseSqlServer(catalogConnectionString,
    sql => sql.MigrationsHistoryTable("__CatalogMigrationsHistory")));
builder.Services.AddScoped<ICatalogProductService, CatalogProductService>();
builder.Services.AddScoped<ICatalogExperienceService, CatalogExperienceService>();
var catalogLogin = new CatalogLogin(builder.Configuration, builder.Environment);
builder.Services.AddSingleton(catalogLogin);
builder.Services.AddScoped<RecommendationProductService>();
builder.Services.AddScoped<IRecommendationProductService>(sp => sp.GetRequiredService<RecommendationProductService>());
builder.Services.AddScoped<IAiHistoryService, AiHistoryService>();
builder.Services.AddScoped<ISavedOutfitService, SavedOutfitService>();
builder.Services.AddScoped<IAiFeedbackService, AiFeedbackService>();
builder.Services.AddScoped<IRecommendationFeedbackRanking, RecommendationFeedbackRanking>();
builder.Services.AddScoped<IAdminDashboardService, AdminDashboardService>();

// Register AI Recommendation Service with typed HttpClient
builder.Services.AddHttpClient<IAiRecommendationService, AiRecommendationService>(client =>
{
    // Compose supplies ai-service DNS. The localhost default remains useful only
    // when the API itself is deliberately run outside Docker.
    var aiBaseUrl = builder.Configuration["AiService:BaseUrl"] ?? "http://ai-service:8000";
    client.BaseAddress = new Uri(aiBaseUrl.TrimEnd('/') + "/");
    client.Timeout = TimeSpan.FromSeconds(60);//
});

builder.Services.AddScoped<IAuthRepository, AuthRepository>();
<<<<<<< Updated upstream
builder.Services.AddSingleton<IGoogleIdentityVerifier, GoogleIdentityVerifier>();
builder.Services.AddScoped<IIdentityOnboardingService, IdentityOnboardingService>();
builder.Services.AddScoped<IMerchantSupportService, MerchantSupportService>();
=======
builder.Services.AddHttpClient<IFacebookIdentityVerifier, FacebookIdentityVerifier>(client =>
{
    client.BaseAddress = new Uri("https://graph.facebook.com/v27.0/");
    client.Timeout = TimeSpan.FromSeconds(10);
});
>>>>>>> Stashed changes
builder.Services.AddScoped<IAccountManagementRepository, AccountManagementRepository>();
builder.Services.AddScoped<IFashionProfileRepository, FashionProfileRepository>();
builder.Services.AddScoped<IMasterDataRepository, MasterDataRepository>();
builder.Services.AddScoped<IAuthService, AuthService>();
builder.Services.AddScoped<IAccountManagementService, AccountManagementService>();
builder.Services.AddScoped<IFashionProfileService, FashionProfileService>();
builder.Services.AddScoped<ICampaignRepository, CampaignRepository>();
builder.Services.AddScoped<ICampaignService, CampaignService>();
builder.Services.AddScoped<ICampaignImageStorage, CampaignImageStorage>();
builder.Services.AddScoped<IPostService, PostService>();
builder.Services.AddScoped<IEngagementService, EngagementService>();
builder.Services.AddScoped<IAdminPostService, AdminPostService>();
builder.Services.AddScoped<IMerchantProductService, MerchantProductService>();
builder.Services.AddScoped<IAdminReportService, AdminReportService>();
builder.Services.AddScoped<IVipService, VipService>();
builder.Services.AddScoped<IPasswordResetService, PasswordResetService>();
builder.Services.AddScoped<IPasswordResetEmailSender, SmtpPasswordResetEmailSender>();
builder.Services.AddSingleton<PasswordResetEmailQueue>();
builder.Services.AddSingleton<IPasswordResetEmailQueue>(services => services.GetRequiredService<PasswordResetEmailQueue>());
builder.Services.AddHostedService(services => services.GetRequiredService<PasswordResetEmailQueue>());
builder.Services.AddRateLimiter(options =>
{
    options.RejectionStatusCode = StatusCodes.Status429TooManyRequests;
    options.AddPolicy("forgot-password", context =>
        RateLimitPartition.GetFixedWindowLimiter(
            context.Connection.RemoteIpAddress?.ToString() ?? "unknown",
            _ => new FixedWindowRateLimiterOptions
            {
                PermitLimit = 5,
                Window = TimeSpan.FromMinutes(15),
                QueueLimit = 0,
                AutoReplenishment = true
            }));
    options.AddPolicy("google-login", context =>
        RateLimitPartition.GetFixedWindowLimiter(
            context.Connection.RemoteIpAddress?.ToString() ?? "unknown",
            _ => new FixedWindowRateLimiterOptions
            {
                PermitLimit = 20,
                Window = TimeSpan.FromMinutes(5),
                QueueLimit = 0,
                AutoReplenishment = true
            }));
    options.AddPolicy("facebook-login", context =>
        RateLimitPartition.GetFixedWindowLimiter(
            context.Connection.RemoteIpAddress?.ToString() ?? "unknown",
            _ => new FixedWindowRateLimiterOptions
            {
                PermitLimit = 20,
                Window = TimeSpan.FromMinutes(5),
                QueueLimit = 0,
                AutoReplenishment = true
            }));
    options.OnRejected = async (context, cancellationToken) =>
    {
        context.HttpContext.Response.ContentType = "application/json";
        await context.HttpContext.Response.WriteAsJsonAsync(
            FashionAI.Core.DTOs.ApiResponse<object>.Fail("Too many requests.", "Please wait before requesting another password reset."),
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
builder.Services.AddAuthentication("ApplicationBearer")
    .AddPolicyScheme("ApplicationBearer", "Application bearer token", options =>
    {
        options.ForwardDefaultSelector = context =>
        {
            if (builder.Environment.IsDevelopment() &&
                (context.Request.Path.StartsWithSegments("/api/v1/products") ||
                 context.Request.Path.StartsWithSegments("/api/v1/categories") ||
                 context.Request.Path.StartsWithSegments("/api/v1/catalog")))
            {
                var authorization = context.Request.Headers.Authorization.ToString();
                if (authorization.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase))
                {
                    var token = authorization[7..].Trim();
                    var handler = new JwtSecurityTokenHandler();
                    if (handler.CanReadToken(token) && handler.ReadJwtToken(token).Audiences.Contains("FashionAI.Catalog"))
                        return "CatalogBearer";
                }
            }
            return JwtBearerDefaults.AuthenticationScheme;
        };
    })
    .AddJwtBearer("CatalogBearer", options =>
    {
        options.MapInboundClaims = false;
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuerSigningKey = true,
            IssuerSigningKey = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(catalogLogin.SigningKey)),
            ValidateIssuer = true, ValidIssuer = "FashionAI",
            ValidateAudience = true, ValidAudience = "FashionAI.Catalog",
            ValidateLifetime = true, RoleClaimType = "Role", NameClaimType = "Email",
            ClockSkew = TimeSpan.FromSeconds(30), ValidAlgorithms = [SecurityAlgorithms.HmacSha256]
        };
    })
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
    var origins = new List<string> { builder.Configuration["Frontend:Origin"] ?? "http://localhost:3000" };
    if (builder.Environment.IsDevelopment())
        origins.AddRange(["http://localhost:3000", "http://localhost:3001"]);
    options.AddPolicy("Frontend", policy => policy
        .WithOrigins(
            builder.Configuration["Frontend:Origin"] ?? "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:3001",
            "http://127.0.0.1:3001",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            // Dedicated local Vite test server used with the rehearsal database.
            "http://localhost:5174",
            "http://127.0.0.1:5174")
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

app.UseStaticFiles(new StaticFileOptions
{
    FileProvider = new Microsoft.Extensions.FileProviders.PhysicalFileProvider(uploadsPath),
    RequestPath = "/uploads"
});

app.UseAuthentication();
app.UseAuthorization();
app.UseRateLimiter();
if (app.Environment.IsDevelopment())
{
    app.MapPost("/api/v1/auth/catalog-login", (CatalogCredentials credentials, CatalogLogin login) =>
    {
        var token = login.Login(credentials.Email, credentials.Password);
        return token is null
            ? Results.Json(new FashionAI.Core.Catalog.ApiResponse<object>(false, "Email hoặc mật khẩu không đúng.", null, ["Invalid credentials"]), statusCode: 401)
            : Results.Ok(new FashionAI.Core.Catalog.ApiResponse<CatalogSession>(true, "Đăng nhập thành công.", new CatalogSession(token, credentials.Email, "merchant")));
    }).RequireRateLimiting("login");
}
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

record CatalogCredentials(string Email, string Password);
record CatalogSession(string AccessToken, string Email, string Role);
