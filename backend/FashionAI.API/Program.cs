using FashionAI.API.Admin;
using FashionAI.API.Catalog;
using FashionAI.API.Feedback;
using FashionAI.API.History;
using FashionAI.API.Recommendation;
using FashionAI.API.SavedOutfits;
using FashionAI.Infrastructure.Data;
using Microsoft.AspNetCore.Diagnostics;
using Microsoft.EntityFrameworkCore;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddOpenApi();
builder.Services.AddHealthChecks();
var connectionString = builder.Configuration.GetConnectionString("DefaultConnection");
if (string.IsNullOrWhiteSpace(connectionString) && builder.Environment.IsDevelopment())
{
    connectionString = "Server=localhost,1433;Database=fashionai_db;User Id=sa;Password=FashionAI_Local_Dev_Only_ChangeMe!2026;Encrypt=True;TrustServerCertificate=True;";
}

if (string.IsNullOrWhiteSpace(connectionString))
{
    throw new InvalidOperationException("ConnectionStrings:DefaultConnection is required.");
}

builder.Services.AddDbContext<AppDbContext>(options => options.UseSqlServer(connectionString));
builder.Services.AddScoped<RecommendationProductService>();
builder.Services.AddScoped<IRecommendationProductService>(sp => sp.GetRequiredService<RecommendationProductService>());
builder.Services.AddScoped<IAiHistoryService, AiHistoryService>();
builder.Services.AddScoped<ISavedOutfitService, SavedOutfitService>();
builder.Services.AddScoped<IAiFeedbackService, AiFeedbackService>();
builder.Services.AddScoped<IAdminDashboardService, AdminDashboardService>();

// Register AI Recommendation Service with typed HttpClient
builder.Services.AddHttpClient<IAiRecommendationService, AiRecommendationService>(client =>
{
    var aiBaseUrl = builder.Configuration["AiService:BaseUrl"] ?? "http://127.0.0.1:8000";
    client.BaseAddress = new Uri(aiBaseUrl.TrimEnd('/') + "/");
    client.Timeout = TimeSpan.FromSeconds(60);
});

builder.Services.AddCors(options =>
{
    options.AddPolicy("Frontend", policy => policy
        .WithOrigins(
            builder.Configuration["Frontend:Origin"] ?? "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:5173",
            "http://127.0.0.1:5173")
        .AllowAnyHeader()
        .AllowAnyMethod()
        .WithExposedHeaders("X-Analysis-Request-Id"));
});

var app = builder.Build();

app.UseExceptionHandler(errorApp => errorApp.Run(async context =>
{
    var exception = context.Features.Get<IExceptionHandlerFeature>()?.Error;
    var logger = context.RequestServices.GetRequiredService<ILogger<Program>>();
    logger.LogError(exception, "Unhandled request failure for {Method} {Path}.",
        context.Request.Method, context.Request.Path);

    var statusCode = exception is BadHttpRequestException badHttp
        ? badHttp.StatusCode
        : StatusCodes.Status500InternalServerError;

    var message = exception is BadHttpRequestException
        ? "The request body or parameter format is invalid."
        : "An unexpected server error occurred.";

    context.Response.StatusCode = statusCode;
    await context.Response.WriteAsJsonAsync(
        ApiResponse<object?>.Failure(message));
}));

if (app.Environment.IsDevelopment())
{
    app.MapOpenApi();
}

app.UseCors("Frontend");
app.MapHealthChecks("/api/v1/health");
app.MapRecommendationProducts();
app.MapAiRecommendations();
app.MapAiHistory();
app.MapSavedOutfits();
app.MapAiFeedback();
app.MapAdminDashboard();

app.Run();

public partial class Program { }
