using System.Net;
using System.Net.Mail;
using System.Text;
using FashionAI.Core.Abstractions;
using Microsoft.Extensions.Configuration;

namespace FashionAI.Infrastructure.Services;

public sealed class SmtpPasswordResetEmailSender(IConfiguration configuration) : IPasswordResetEmailSender, IRegistrationOtpEmailSender
{
    public Task SendAsync(string email, string token, DateTime expiresAt, CancellationToken cancellationToken) =>
        SendEmailAsync(
            email,
            "[FashionAI] Mã xác thực khôi phục mật khẩu",
            $"Mã OTP khôi phục mật khẩu FashionAI của bạn là: {token}\n\nMã có hiệu lực trong 5 phút, đến {expiresAt:HH:mm:ss} UTC. Nếu bạn không yêu cầu thao tác này, hãy bỏ qua email.",
            cancellationToken);

    public Task SendRegistrationOtpAsync(string email, string otp, DateTime expiresAt, CancellationToken cancellationToken) =>
        SendEmailAsync(
            email,
            "[FashionAI] Mã xác minh email đăng ký tài khoản",
            $"Chào bạn,\n\nMã OTP xác minh email đăng ký tài khoản FashionAI của bạn là: {otp}\n\nMã có hiệu lực trong 5 phút, đến {expiresAt:HH:mm:ss} UTC. Vui lòng không chia sẻ mã này với bất kỳ ai.\n\nNếu bạn không yêu cầu đăng ký tài khoản FashionAI, hãy bỏ qua email này.",
            cancellationToken);

    private async Task SendEmailAsync(string email, string subject, string body, CancellationToken cancellationToken)
    {
        var host = configuration["Email:Smtp:Host"];
        var fromAddress = configuration["Email:Smtp:SenderEmail"] ?? configuration["Email:Smtp:FromAddress"];
        if (string.IsNullOrWhiteSpace(host) || string.IsNullOrWhiteSpace(fromAddress))
            throw new InvalidOperationException("Email SMTP configuration is incomplete.");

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
            From = new MailAddress(fromAddress, configuration["Email:Smtp:SenderName"] ?? configuration["Email:Smtp:FromName"] ?? "FashionAI", Encoding.UTF8),
            Subject = subject,
            Body = body,
            SubjectEncoding = Encoding.UTF8,
            BodyEncoding = Encoding.UTF8,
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
