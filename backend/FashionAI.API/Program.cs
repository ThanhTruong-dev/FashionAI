using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;
using FashionAI.API;
using FashionAI.Core.Catalog;
using FashionAI.Infrastructure.Catalog;
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.AspNetCore.Mvc;
using Microsoft.IdentityModel.Tokens;
using System.Text;
using System.Threading.RateLimiting;
using Microsoft.AspNetCore.RateLimiting;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddOpenApi();
builder.Services.AddControllers();
builder.Services.Configure<ApiBehaviorOptions>(options => options.InvalidModelStateResponseFactory = context =>
    new BadRequestObjectResult(new ApiResponse<object>(false, "Dữ liệu không hợp lệ.", null,
        context.ModelState.Values.SelectMany(v => v.Errors).Select(e => e.ErrorMessage).ToArray())));
var catalogLogin = new CatalogLogin(builder.Configuration, builder.Environment);
builder.Services.AddSingleton(catalogLogin);
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme).AddJwtBearer(options =>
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
    options.Events = new JwtBearerEvents
    {
        OnChallenge = async context =>
        {
            context.HandleResponse();
            context.Response.StatusCode = 401;
            await context.Response.WriteAsJsonAsync(new ApiResponse<object>(false, "Vui lòng đăng nhập API.", null, ["Unauthorized"]));
        },
        OnForbidden = async context =>
        {
            context.Response.StatusCode = 403;
            await context.Response.WriteAsJsonAsync(new ApiResponse<object>(false, "Bạn không có quyền truy cập.", null, ["Forbidden"]));
        }
    };
});
builder.Services.AddAuthorization();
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
        await context.HttpContext.Response.WriteAsJsonAsync(new ApiResponse<object>(false, "Thử đăng nhập quá nhiều lần. Vui lòng chờ một phút.", null, ["Rate limited"]), ct);
    };
});
builder.Services.AddHealthChecks();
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
app.Use(async (context, next) =>
{
    try { await next(context); }
    catch (CatalogException ex)
    {
        context.Response.StatusCode = ex.StatusCode;
        await context.Response.WriteAsJsonAsync(new ApiResponse<object>(false, ex.Message, null, [ex.Message]));
    }
    catch (Exception ex) when (!context.Response.HasStarted)
    {
        app.Logger.LogError(ex, "Catalog request failed");
        context.Response.StatusCode = 500;
        await context.Response.WriteAsJsonAsync(new ApiResponse<object>(false, "Không thể xử lý yêu cầu. Vui lòng kiểm tra backend và kết nối database.", null, ["Server error"]));
    }
});

if (app.Environment.IsDevelopment())
{
    app.MapOpenApi();
}

app.UseCors("Frontend");
app.UseAuthentication();
app.UseAuthorization();
app.UseRateLimiter();
if (app.Environment.IsDevelopment())
{
    app.MapPost("/api/v1/auth/catalog-login", (CatalogCredentials credentials, CatalogLogin login) =>
    {
        var token = login.Login(credentials.Email, credentials.Password);
        return token is null
            ? Results.Json(new ApiResponse<object>(false, "Email hoặc mật khẩu không đúng.", null, ["Invalid credentials"]), statusCode: 401)
            : Results.Ok(new ApiResponse<CatalogSession>(true, "Đăng nhập thành công.", new CatalogSession(token, credentials.Email, "merchant")));
    }).RequireRateLimiting("login");
}
app.MapControllers();
app.MapHealthChecks("/api/v1/health");

app.Run();

record CatalogCredentials(string Email, string Password);
record CatalogSession(string AccessToken, string Email, string Role);
