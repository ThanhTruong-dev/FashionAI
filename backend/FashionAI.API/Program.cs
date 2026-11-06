using FashionAI.API;
using FashionAI.Core.Catalog;
using FashionAI.Infrastructure.Catalog;
using Microsoft.AspNetCore.RateLimiting;
using System.IdentityModel.Tokens.Jwt;
using AccountResponse = FashionAI.Core.DTOs.ApiResponse<object>;
using FashionAI.Infrastructure.Data;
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
builder.Services.AddControllers();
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
var connectionString = builder.Configuration.GetConnectionString("DefaultConnection");
if (string.IsNullOrWhiteSpace(connectionString))
{
    throw new InvalidOperationException("ConnectionStrings:DefaultConnection is required.");
}

builder.Services.AddDbContext<AppDbContext>(options => options.UseSqlServer(connectionString));
builder.Services.AddDbContext<CatalogDbContext>(options => options.UseSqlServer(connectionString,
    sql => sql.MigrationsHistoryTable("__CatalogMigrationsHistory")));
builder.Services.AddScoped<ICatalogProductService, CatalogProductService>();
builder.Services.AddScoped<ICatalogExperienceService, CatalogExperienceService>();
var catalogLogin = new CatalogLogin(builder.Configuration, builder.Environment);
builder.Services.AddSingleton(catalogLogin);
builder.Services.AddScoped<IAuthRepository, AuthRepository>();
builder.Services.AddScoped<IAccountManagementRepository, AccountManagementRepository>();
builder.Services.AddScoped<IFashionProfileRepository, FashionProfileRepository>();
builder.Services.AddScoped<IMasterDataRepository, MasterDataRepository>();
builder.Services.AddScoped<IAuthService, AuthService>();
builder.Services.AddScoped<IAccountManagementService, AccountManagementService>();
builder.Services.AddScoped<IFashionProfileService, FashionProfileService>();
builder.Services.AddScoped<IMasterDataService, MasterDataService>();
var jwtSecret = builder.Configuration["Auth:JwtSecret"];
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
                }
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
        .WithOrigins(origins.Distinct().ToArray())
        .AllowAnyHeader()
        .AllowAnyMethod());
});

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.MapOpenApi();
}

app.UseCors("Frontend");
app.UseMiddleware<ApiExceptionMiddleware>();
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

app.Run();

record CatalogCredentials(string Email, string Password);
record CatalogSession(string AccessToken, string Email, string Role);
