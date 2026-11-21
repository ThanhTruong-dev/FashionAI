using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Text;
using FashionAI.Core.DTOs;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.IdentityModel.Tokens;

// These regressions use only memory and test signing keys. No database or external service is contacted.
var passed = 0;
async Task Check(string name, Func<Task> test)
{
    await test();
    Console.WriteLine($"PASS {name}");
    passed++;
}
void Assert(bool condition, string message)
{
    if (!condition) throw new InvalidOperationException(message);
}
async Task Reject(Fixture fixture, string token)
{
    var result = await fixture.Service.RefreshAsync(new RefreshRequest { RefreshToken = token }, default);
    Assert(result.StatusCode == 401 && result.Data is null, "Invalid refresh was accepted.");
    Assert(fixture.Repository.Sessions.Count == 1 && fixture.Repository.Session.RevokedAt is null, "Rejected refresh modified sessions.");
}

await Check("expired access can refresh, rotates session and blocks refresh reuse", async () =>
{
    var fixture = new Fixture();
    var expiredAccess = fixture.Token("access", DateTime.UtcNow.AddMinutes(-1));
    Assert(new JwtSecurityTokenHandler().ReadJwtToken(expiredAccess).ValidTo < DateTime.UtcNow, "Access fixture is not expired.");
    var refresh = fixture.Token();
    var original = fixture.Repository.Session;
    var result = await fixture.Service.RefreshAsync(new RefreshRequest { RefreshToken = refresh }, default);
    Assert(result.StatusCode == 200 && result.Data is not null, "Valid refresh rejected.");
    var access = new JwtSecurityTokenHandler().ReadJwtToken(result.Data!.AccessToken);
    var nextRefresh = new JwtSecurityTokenHandler().ReadJwtToken(result.Data.RefreshToken);
    var nextSessionId = Guid.Parse(access.Claims.Single(claim => claim.Type == "SessionId").Value);
    Assert(nextSessionId != original.SessionId && original.RevokedAt.HasValue, "Old session was not replaced/revoked.");
    Assert(fixture.Repository.Sessions[nextSessionId].ExpiresAt == original.ExpiresAt, "Absolute deadline changed.");
    Assert(nextRefresh.ValidTo == new JwtSecurityTokenHandler().ReadJwtToken(refresh).ValidTo, "Refresh deadline changed.");
    Assert(result.Data.ExpiresIn == 900 && access.ValidTo > DateTime.UtcNow, "Access lifetime is incorrect.");
    var reused = await fixture.Service.RefreshAsync(new RefreshRequest { RefreshToken = refresh }, default);
    Assert(reused.StatusCode == 401, "Consumed refresh was reused.");
});
await Check("SQL timestamps without DateTime kind retain UTC expiry", async () =>
{
    var f = new Fixture(); var token = f.Token();
    f.Repository.Session.ExpiresAt = DateTime.SpecifyKind(f.Repository.Session.ExpiresAt, DateTimeKind.Unspecified);
    var result = await f.Service.RefreshAsync(new RefreshRequest { RefreshToken = token }, default);
    var before = new JwtSecurityTokenHandler().ReadJwtToken(token);
    var after = new JwtSecurityTokenHandler().ReadJwtToken(result.Data!.RefreshToken);
    Assert(before.ValidTo == after.ValidTo, "SQL UTC timestamp was shifted to local time.");
});
await Check("access tokens rejected as refresh tokens", async () => { var f = new Fixture(); await Reject(f, f.Token("access")); });
await Check("expired refresh rejected without clock-skew grace", async () => { var f = new Fixture(); await Reject(f, f.Token(expires: DateTime.UtcNow.AddSeconds(-1))); });
await Check("wrong signing key rejected", async () => { var f = new Fixture(); await Reject(f, f.Token(key: new string('x', 64))); });
await Check("wrong issuer rejected", async () => { var f = new Fixture(); await Reject(f, f.Token(issuer: "other")); });
await Check("wrong audience rejected", async () => { var f = new Fixture(); await Reject(f, f.Token(audience: "other")); });
await Check("malformed refresh rejected", async () => await Reject(new Fixture(), "invalid.jwt.value"));
await Check("future token rejected", async () => { var f = new Fixture(); await Reject(f, f.Token(notBefore: DateTime.UtcNow.AddMinutes(1))); });
await Check("wrong token algorithm rejected", async () => { var f = new Fixture(); await Reject(f, f.Token(algorithm: SecurityAlgorithms.HmacSha512)); });
await Check("missing token type rejected", async () => { var f = new Fixture(); await Reject(f, f.Token(type: null)); });
await Check("different account id rejected", async () => { var f = new Fixture(); await Reject(f, f.Token(accountId: 999)); });
await Check("different public user rejected", async () => { var f = new Fixture(); await Reject(f, f.Token(publicId: Guid.NewGuid())); });
await Check("different session rejected", async () => { var f = new Fixture(); await Reject(f, f.Token(sessionId: Guid.NewGuid())); });
await Check("revoked database session rejected", async () =>
{
    var f = new Fixture(); var token = f.Token(); f.Repository.Session.RevokedAt = DateTime.UtcNow;
    Assert((await f.Service.RefreshAsync(new RefreshRequest { RefreshToken = token }, default)).StatusCode == 401, "Revoked session accepted.");
});
await Check("expired database session rejected even when JWT remains valid", async () =>
{
    var f = new Fixture(); var token = f.Token(); f.Repository.Session.ExpiresAt = DateTime.UtcNow.AddSeconds(-1);
    Assert((await f.Service.RefreshAsync(new RefreshRequest { RefreshToken = token }, default)).StatusCode == 401, "Expired session accepted.");
});
await Check("disabled user rejected", async () =>
{
    var f = new Fixture(); f.Repository.User = f.Repository.User with { Status = "suspended" }; await Reject(f, f.Token());
});
await Check("current database identity and role replace stale token claims", async () =>
{
    var f = new Fixture(); var token = f.Token(); f.Repository.User = f.Repository.User with { Role = "Merchant", FullName = "Current name", Email = "changed@example.invalid" };
    var response = (await f.Service.RefreshAsync(new RefreshRequest { RefreshToken = token }, default)).Data!;
    var jwt = new JwtSecurityTokenHandler().ReadJwtToken(response.AccessToken);
    Assert(response.Role == "Merchant" && response.FullName == "Current name" && response.Email == "changed@example.invalid", "Response identity was stale.");
    Assert(jwt.Claims.Single(c => c.Type == "Role").Value == "Merchant" && jwt.Claims.Single(c => c.Type == "Email").Value == response.Email, "Token identity was stale.");
});
await Check("only one concurrent refresh succeeds", async () =>
{
    var f = new Fixture(); var token = f.Token();
    var results = await Task.WhenAll(Enumerable.Range(0, 8).Select(_ => Task.Run(() => f.Service.RefreshAsync(new RefreshRequest { RefreshToken = token }, default))));
    Assert(results.Count(result => result.StatusCode == 200) == 1 && f.Repository.Sessions.Count == 2, "Multiple rotations succeeded.");
});
await Check("logout revokes only the refresh token's session", async () =>
{
    var fixture = new Fixture();
    var refresh = fixture.Token();
    var other = new UserSession { UserId = fixture.Repository.User.Id, ExpiresAt = DateTime.UtcNow.AddDays(1) };
    fixture.Repository.Sessions.Add(other.SessionId, other);
    Assert(await fixture.Service.LogoutAsync(new RefreshRequest { RefreshToken = refresh }, default), "Logout rejected the active refresh session.");
    Assert(fixture.Repository.Session.RevokedAt.HasValue, "Logout did not revoke its session.");
    Assert(other.RevokedAt is null, "Logout revoked a different session on another device.");
    Assert((await fixture.Service.RefreshAsync(new RefreshRequest { RefreshToken = refresh }, default)).StatusCode == 401,
        "A logged-out refresh token was accepted.");
});
await Check("logout rejects access tokens and malformed refresh tokens", async () =>
{
    var fixture = new Fixture();
    Assert(!await fixture.Service.LogoutAsync(new RefreshRequest { RefreshToken = fixture.Token("access") }, default), "Logout accepted an access token.");
    Assert(!await fixture.Service.LogoutAsync(new RefreshRequest { RefreshToken = "invalid.jwt" }, default), "Logout accepted a malformed token.");
    Assert(fixture.Repository.Session.RevokedAt is null, "Rejected logout modified the session.");
});
await Check("access token capped at original session expiry", async () =>
{
    var f = new Fixture(); f.Repository.Session.ExpiresAt = DateTime.UtcNow.AddMinutes(2); var token = f.Token();
    var response = (await f.Service.RefreshAsync(new RefreshRequest { RefreshToken = token }, default)).Data!;
    var jwt = new JwtSecurityTokenHandler().ReadJwtToken(response.AccessToken);
    Assert(response.ExpiresIn <= 120 && jwt.ValidTo <= f.Repository.Session.ExpiresAt, "Access outlived original session.");
});
foreach (var remember in new[] { false, true })
{
    await Check($"login creates {(remember ? 30 : 1)}-day session and refresh deadline", async () =>
    {
        var f = new Fixture();
        var response = (await f.Service.LoginAsync(new LoginRequest { Email = f.Repository.User.Email, Password = Fixture.Password, RememberMe = remember }, new LoginSessionContext("test", "test", "test", "test", "127.0.0.1"), default)).Data!;
        Assert(response is not null, "Login failed.");
        var jwt = new JwtSecurityTokenHandler().ReadJwtToken(response!.RefreshToken);
        Assert(Math.Abs((jwt.ValidTo - DateTime.UtcNow).TotalDays - (remember ? 30 : 1)) < 0.001, "Remember deadline incorrect.");
        Assert(response.ExpiresIn == 900, "Login access lifetime changed.");
    });
}
await Check("Jwt:SigningKey fallback works and 3-arg constructor safely returns 503 on Facebook login", async () =>
{
    var f = new Fixture();
    var ctx = new LoginSessionContext("test", "test", "test", "test", "127.0.0.1");
    var fallbackConfig = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
    {
        ["Jwt:SigningKey"] = Fixture.Key,
        ["Auth:Issuer"] = "test-issuer",
        ["Auth:Audience"] = "test-audience"
    }).Build();
    var fallbackAuth = new AuthService(f.Repository, f.Repository, fallbackConfig);
    var login = await fallbackAuth.LoginAsync(new LoginRequest { Email = f.Repository.User.Email, Password = Fixture.Password }, ctx, default);
    Assert(login.StatusCode == 200 && !string.IsNullOrWhiteSpace(login.Data?.RefreshToken), "Jwt:SigningKey fallback failed to issue tokens.");
    var refreshed = await fallbackAuth.RefreshAsync(new RefreshRequest { RefreshToken = login.Data!.RefreshToken }, default);
    Assert(refreshed.StatusCode == 200, "Jwt:SigningKey fallback failed to refresh session.");
    Assert(await fallbackAuth.LogoutAsync(new RefreshRequest { RefreshToken = refreshed.Data!.RefreshToken }, default), "Jwt:SigningKey fallback failed to revoke session.");
    var fbResult = await fallbackAuth.LoginWithFacebookAsync(new FacebookLoginRequest { AccessToken = "dummy" }, ctx, default);
    Assert(fbResult.StatusCode == 503, "3-arg AuthService constructor should return 503 instead of throwing NullReferenceException.");
});
Console.WriteLine($"Auth refresh regressions: {passed} passed.");

sealed class Fixture
{
    public const string Key = "test-only-refresh-key-not-a-real-secret-0123456789abcdefghijklmnop";
    public const string Password = "test-only-password";
    private static readonly string PasswordHash = BCrypt.Net.BCrypt.HashPassword(Password, workFactor: 4);
    public MemoryRepository Repository { get; } = new(PasswordHash);
    public AuthService Service { get; }
    public Fixture() => Service = new AuthService(Repository, Repository, new UnsupportedFacebookVerifier(), new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?> { ["Auth:JwtSecret"] = Key, ["Auth:Issuer"] = "test-issuer", ["Auth:Audience"] = "test-audience" }).Build());
    public string Token(string? type = "refresh", DateTime? expires = null, string key = Key, string issuer = "test-issuer", string audience = "test-audience", DateTime? notBefore = null, string algorithm = SecurityAlgorithms.HmacSha256, int? accountId = null, Guid? publicId = null, Guid? sessionId = null)
    {
        var claims = new List<Claim>
        {
            new("UserId", (publicId ?? Repository.User.PublicId).ToString()),
            new("user_id", (accountId ?? Repository.User.Id).ToString()),
            new("SessionId", (sessionId ?? Repository.Session.SessionId).ToString()),
            new("Role", "Admin"), new("Email", "stale@example.invalid")
        };
        if (type is not null) claims.Add(new Claim("token_type", type));
        var token = new JwtSecurityToken(issuer, audience, claims, notBefore ?? DateTime.UtcNow.AddHours(-1), expires ?? Repository.Session.ExpiresAt, new SigningCredentials(new SymmetricSecurityKey(Encoding.UTF8.GetBytes(key)), algorithm));
        return new JwtSecurityTokenHandler().WriteToken(token);
    }
}

sealed class MemoryRepository : IAuthRepository, IAccountManagementRepository
{
    private readonly object gate = new();
    public AuthUser User { get; set; }
    public UserSession Session { get; }
    public Dictionary<Guid, UserSession> Sessions { get; } = new();
    public MemoryRepository(string passwordHash)
    {
        User = new AuthUser(42, Guid.NewGuid(), "test@example.invalid", passwordHash, "active", "Test User", null, "Shopper");
        Session = new UserSession { UserId = User.Id, ExpiresAt = DateTime.UtcNow.AddDays(30) };
        Sessions.Add(Session.SessionId, Session);
    }
    public Task<AuthUser?> FindByEmailAsync(string email, CancellationToken cancellationToken) => Task.FromResult<AuthUser?>(User.Email == email ? User : null);
    public Task<AuthUser?> FindByPublicIdAsync(Guid id, CancellationToken cancellationToken) => Task.FromResult<AuthUser?>(User.PublicId == id ? User : null);
    public Task<AuthUser?> FindByGoogleSubjectAsync(string subject, CancellationToken cancellationToken) => throw new NotSupportedException("OAuth is outside the refresh fixture.");
    public Task<bool> LinkGoogleSubjectAsync(string email, string subject, CancellationToken cancellationToken) => throw new NotSupportedException("OAuth is outside the refresh fixture.");
    public Task<AuthUser?> FindByFacebookSubjectAsync(string subject, CancellationToken cancellationToken) => throw new NotSupportedException("OAuth is outside the refresh fixture.");
    public Task<UserSession?> GetSessionAsync(int userId, Guid id, CancellationToken cancellationToken)
    {
        lock (gate) return Task.FromResult(Sessions.TryGetValue(id, out var session) && session.UserId == userId && session.RevokedAt is null ? session : null);
    }
    public Task<bool> RotateSessionAsync(Guid id, UserSession replacement, DateTime now, CancellationToken cancellationToken)
    {
        lock (gate)
        {
            if (!Sessions.TryGetValue(id, out var old) || old.UserId != replacement.UserId || old.RevokedAt.HasValue || old.ExpiresAt <= now || old.ExpiresAt != replacement.ExpiresAt || User.Status != "active") return Task.FromResult(false);
            old.RevokedAt = now; Sessions.Add(replacement.SessionId, replacement); return Task.FromResult(true);
        }
    }
    public Task<bool> RevokeSessionAsync(int userId, Guid sessionId, DateTime now, CancellationToken cancellationToken)
    {
        lock (gate)
        {
            if (!Sessions.TryGetValue(sessionId, out var session) || session.UserId != userId ||
                session.RevokedAt.HasValue || session.ExpiresAt <= now || User.Status != "active")
                return Task.FromResult(false);
            session.RevokedAt = now;
            return Task.FromResult(true);
        }
    }
    public Task CreateSessionAsync(UserSession session, CancellationToken cancellationToken) { lock (gate) Sessions.Add(session.SessionId, session); return Task.CompletedTask; }
    public Task<bool> EmailExistsAsync(string email, CancellationToken cancellationToken) => throw new NotSupportedException();
    public Task<bool> UsernameExistsAsync(string username, CancellationToken cancellationToken) => throw new NotSupportedException();
    public Task<Role?> FindRoleByCodeAsync(string code, CancellationToken cancellationToken) => throw new NotSupportedException();
    public Task<bool> CreateAccountAsync(User user, UserProfile profile, int roleId, bool merchant, CancellationToken cancellationToken) => throw new NotSupportedException();
    public Task<User?> FindUserByPublicIdAsync(Guid publicId, CancellationToken cancellationToken) => throw new NotSupportedException();
    public Task<UserProfile?> FindProfileByUserIdAsync(int userId, CancellationToken cancellationToken) => throw new NotSupportedException();
    public Task AddProfileAsync(UserProfile profile, CancellationToken cancellationToken) => throw new NotSupportedException();
    public Task<bool> EmailExistsAsync(string email, int exceptUserId, CancellationToken cancellationToken) => throw new NotSupportedException();
    public Task<bool> UsernameExistsAsync(string username, int exceptUserId, CancellationToken cancellationToken) => throw new NotSupportedException();
    public Task<IReadOnlyList<UserSession>> GetActiveSessionsAsync(int userId, CancellationToken cancellationToken) => throw new NotSupportedException();
    public Task<bool> IsSessionActiveAsync(Guid id, Guid sessionId, CancellationToken cancellationToken) => throw new NotSupportedException();
    public Task<int> RevokeOtherSessionsAsync(int userId, Guid current, DateTime now, CancellationToken cancellationToken) => throw new NotSupportedException();
    public Task AddDataExportRequestAsync(DataExportRequest request, CancellationToken cancellationToken) => throw new NotSupportedException();
    public Task AddDeletionRequestAsync(AccountDeletionRequest request, CancellationToken cancellationToken) => throw new NotSupportedException();
    public Task SaveChangesAsync(CancellationToken cancellationToken) => throw new NotSupportedException();
}

sealed class UnsupportedFacebookVerifier : IFacebookIdentityVerifier
{
    public Task<FacebookIdentity?> VerifyAccessTokenAsync(string accessToken, CancellationToken cancellationToken) =>
        throw new NotSupportedException("OAuth is outside the refresh fixture.");
}
