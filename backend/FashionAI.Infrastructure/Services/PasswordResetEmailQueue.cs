using System.Threading.Channels;
using FashionAI.Core.Abstractions;
using FashionAI.Infrastructure.Data;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace FashionAI.Infrastructure.Services;

public sealed class PasswordResetEmailQueue(
    IServiceScopeFactory serviceScopeFactory,
    ILogger<PasswordResetEmailQueue> logger) : BackgroundService, IPasswordResetEmailQueue
{
    private readonly Channel<PasswordResetEmailJob> _jobs = Channel.CreateBounded<PasswordResetEmailJob>(
        new BoundedChannelOptions(1024)
        {
            FullMode = BoundedChannelFullMode.Wait,
            SingleReader = true,
            SingleWriter = false
        });

    public bool TryEnqueue(PasswordResetEmailJob job) => _jobs.Writer.TryWrite(job);

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        await foreach (var job in _jobs.Reader.ReadAllAsync(stoppingToken))
        {
            if (job.ResetTokenId is not int tokenId || job.Email is null || job.Token is null)
                continue;

            try
            {
                await using var scope = serviceScopeFactory.CreateAsyncScope();
                var dbContext = scope.ServiceProvider.GetRequiredService<AppDbContext>();
                var tokenIsValid = await dbContext.PasswordResetTokens.AnyAsync(
                    reset => reset.Id == tokenId && reset.UsedAt == null && reset.ExpiresAt > DateTime.UtcNow,
                    stoppingToken);
                if (!tokenIsValid)
                    continue;

                var sender = scope.ServiceProvider.GetRequiredService<IPasswordResetEmailSender>();
                await sender.SendAsync(job.Email, job.Token, job.ExpiresAt, stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                throw;
            }
            catch (Exception exception)
            {
                logger.LogError("Password reset email delivery failed ({ExceptionType}); invalidating the reset token.", exception.GetType().Name);
                await InvalidateTokenAsync(tokenId, stoppingToken);
            }
        }
    }

    private async Task InvalidateTokenAsync(int tokenId, CancellationToken cancellationToken)
    {
        try
        {
            await using var scope = serviceScopeFactory.CreateAsyncScope();
            var dbContext = scope.ServiceProvider.GetRequiredService<AppDbContext>();
            await dbContext.PasswordResetTokens
                .Where(reset => reset.Id == tokenId && reset.UsedAt == null)
                .ExecuteUpdateAsync(update => update.SetProperty(reset => reset.UsedAt, DateTime.UtcNow), cancellationToken);
        }
        catch (Exception exception) when (exception is not OperationCanceledException)
        {
            logger.LogCritical("Could not invalidate reset token {ResetTokenId} after email delivery failure ({ExceptionType}).", tokenId, exception.GetType().Name);
        }
    }
}
