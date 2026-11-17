using System.Net;
using System.Net.Mail;
using FashionAI.Core.Abstractions;
using Microsoft.Extensions.Configuration;

namespace FashionAI.Infrastructure.Services;

public sealed class SmtpPasswordResetEmailSender(IConfiguration configuration) : IPasswordResetEmailSender
{
    public async Task SendAsync(string email, string token, DateTime expiresAt, CancellationToken cancellationToken)
    {
        var host = configuration["Email:Smtp:Host"];
        var fromAddress = configuration["Email:Smtp:SenderEmail"] ?? configuration["Email:Smtp:FromAddress"];
        if (string.IsNullOrWhiteSpace(host) || string.IsNullOrWhiteSpace(fromAddress))
            throw new InvalidOperationException("Password reset email configuration is incomplete.");

        var portSetting = configuration["Email:Smtp:Port"];
        var port = string.IsNullOrWhiteSpace(portSetting) ? 587 : int.TryParse(portSetting, out var parsedPort) ? parsedPort : 0;
        if (port is < 1 or > 65535)
            throw new InvalidOperationException("Email:Smtp:Port must be between 1 and 65535.");
        var timeoutSetting = configuration["Email:Smtp:TimeoutMilliseconds"];
        var timeout = string.IsNullOrWhiteSpace(timeoutSetting) ? 15000 : int.TryParse(timeoutSetting, out var parsedTimeout) ? parsedTimeout : 0;
        if (timeout is < 1 or > 120000)
            throw new InvalidOperationException("Email:Smtp:TimeoutMilliseconds must be between 1 and 120000.");
        var sslSetting = configuration["Email:Smtp:EnableSsl"];
        var enableSsl = true;
        if (!string.IsNullOrWhiteSpace(sslSetting) && !bool.TryParse(sslSetting, out enableSsl))
            throw new InvalidOperationException("Email:Smtp:EnableSsl must be true or false.");
        var message = new MailMessage
        {
            From = new MailAddress(fromAddress, configuration["Email:Smtp:SenderName"] ?? configuration["Email:Smtp:FromName"] ?? "FashionAI"),
            Subject = "[FashionAI] M? x?c th?c kh?i ph?c m?t kh?u",
            Body = $"M? OTP kh?i ph?c m?t kh?u FashionAI c?a b?n l?: {token}\n\nM? c? hi?u l?c trong 5 ph?t, ??n {expiresAt:HH:mm:ss} UTC. N?u b?n kh?ng y?u c?u thao t?c n?y, h?y b? qua email.",
            IsBodyHtml = false
        };
        message.To.Add(email);

        using var client = new SmtpClient(host, port)
        {
            EnableSsl = enableSsl,
            Timeout = timeout
        };
        using (message)
        {
            var username = configuration["Email:Smtp:Username"];
            var password = configuration["Email:Smtp:Password"]?.Replace(" ", string.Empty, StringComparison.Ordinal);
            if (!string.IsNullOrWhiteSpace(username) || !string.IsNullOrWhiteSpace(password))
            {
                if (string.IsNullOrWhiteSpace(username) || string.IsNullOrWhiteSpace(password))
                    throw new InvalidOperationException("Both Email:Smtp:Username and Email:Smtp:Password are required for SMTP authentication.");
                client.Credentials = new NetworkCredential(username, password);
            }

            await client.SendMailAsync(message, cancellationToken);
        }
    }
}
