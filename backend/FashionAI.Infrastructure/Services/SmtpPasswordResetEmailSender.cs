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
        var fromAddress = configuration["Email:Smtp:FromAddress"];
        var resetUrl = configuration["Email:PasswordResetUrl"];
        if (string.IsNullOrWhiteSpace(host) || string.IsNullOrWhiteSpace(fromAddress) || string.IsNullOrWhiteSpace(resetUrl))
            throw new InvalidOperationException("Password reset email configuration is incomplete.");
        if (!Uri.TryCreate(resetUrl, UriKind.Absolute, out var baseUri) || baseUri.Scheme is not ("http" or "https"))
            throw new InvalidOperationException("Email:PasswordResetUrl must be an absolute HTTP or HTTPS URL.");

        var portSetting = configuration["Email:Smtp:Port"];
        var port = string.IsNullOrWhiteSpace(portSetting) ? 587 : int.TryParse(portSetting, out var parsedPort) ? parsedPort : 0;
        if (port is < 1 or > 65535)
            throw new InvalidOperationException("Email:Smtp:Port must be between 1 and 65535.");
        var uriBuilder = new UriBuilder(baseUri);
        var query = uriBuilder.Query.TrimStart('?');
        uriBuilder.Query = string.IsNullOrEmpty(query)
            ? $"token={Uri.EscapeDataString(token)}"
            : $"{query}&token={Uri.EscapeDataString(token)}";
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
            From = new MailAddress(fromAddress, configuration["Email:Smtp:FromName"] ?? "FashionAI"),
            Subject = "FashionAI - Password Reset",
            Body = $"We received a request to reset your FashionAI password.\n\nReset your password using this link:\n{uriBuilder.Uri.AbsoluteUri}\n\nThis link expires at {expiresAt:O} (UTC). If you did not request a password reset, you can ignore this email.",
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
            var password = configuration["Email:Smtp:Password"];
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
