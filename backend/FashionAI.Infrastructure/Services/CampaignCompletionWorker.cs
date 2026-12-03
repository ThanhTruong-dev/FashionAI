using FashionAI.Core.Interfaces;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace FashionAI.Infrastructure.Services;

public sealed class CampaignCompletionWorker(
    IServiceScopeFactory scopeFactory,
    ILogger<CampaignCompletionWorker> logger) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        using var timer = new PeriodicTimer(TimeSpan.FromMinutes(1));

        do
        {
            try
            {
                await using var scope = scopeFactory.CreateAsyncScope();
                var campaigns = scope.ServiceProvider.GetRequiredService<ICampaignRepository>();
                await campaigns.CompleteExpiredAsync(DateTime.UtcNow, stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                return;
            }
            catch (Exception exception)
            {
                logger.LogError(exception, "Campaign completion failed. The next sweep will retry.");
            }
        }
        while (await timer.WaitForNextTickAsync(stoppingToken));
    }
}
