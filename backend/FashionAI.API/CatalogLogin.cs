using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Text;
using Microsoft.IdentityModel.Tokens;

namespace FashionAI.API;

// This legacy database has no account table. A single local catalog operator is
// configured through environment variables; no demo identity is trusted by the API.
public sealed class CatalogLogin(IConfiguration configuration, IHostEnvironment environment)
{
    public string SigningKey { get; } = configuration["Jwt:SigningKey"]
        ?? Convert.ToBase64String(System.Security.Cryptography.RandomNumberGenerator.GetBytes(48));
    private readonly string? _email = configuration["CatalogLogin:Email"];
    private readonly string? _passwordHash = GetPasswordHash(configuration, environment);

    private static string? GetPasswordHash(IConfiguration config, IHostEnvironment env)
    {
        if (!env.IsDevelopment()) return null;
        var password = config["CatalogLogin:Password"];
        return string.IsNullOrEmpty(password) ? null : BCrypt.Net.BCrypt.HashPassword(password);
    }

    public string? Login(string email, string password)
    {
        if (string.IsNullOrWhiteSpace(email) || string.IsNullOrEmpty(password) || password.Length > 128) return null;
        if (!environment.IsDevelopment() || _passwordHash is null ||
            !string.Equals(email, _email, StringComparison.OrdinalIgnoreCase) ||
            !BCrypt.Net.BCrypt.Verify(password, _passwordHash)) return null;
        var token = new JwtSecurityToken(issuer: "FashionAI", audience: "FashionAI.Catalog",
            claims: [new Claim("UserId", "local-catalog"), new Claim("Email", _email!), new Claim("Role", "Merchant")],
            expires: DateTime.UtcNow.AddHours(8),
            signingCredentials: new SigningCredentials(new SymmetricSecurityKey(Encoding.UTF8.GetBytes(SigningKey)), SecurityAlgorithms.HmacSha256));
        return new JwtSecurityTokenHandler().WriteToken(token);
    }
}
