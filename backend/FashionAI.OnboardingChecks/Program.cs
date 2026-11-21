using System.IdentityModel.Tokens.Jwt;
using System.Reflection;
using FashionAI.Core.DTOs;
using FashionAI.Core.DTOs.Auth;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Services;
using Microsoft.Extensions.Configuration;

var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
{ ["Auth:JwtSecret"] = "Onboarding_checks_only_32_byte_signing_secret" }).Build();
var context = new LoginSessionContext("Test", "Test", "Test", "Test", "127.0.0.1");
if (args.Contains("--integration"))
{
    await SupportIntegrationChecks.RunAsync(configuration, context);
    return;
}
var onboarding = new IdentityOnboardingService(null!, null!, null!);
var version = onboarding.GetContract().Version;
await Reject(async () => await onboarding.EnrollMerchantAsync(Guid.NewGuid(), new() { AcceptContract = false }, context, default), 400);
await Reject(async () => await onboarding.EnrollMerchantAsync(Guid.NewGuid(), new() { AcceptContract = true, ContractVersion = "old" }, context, default), 409);
await Reject(async () => await onboarding.EnrollMerchantAsync(Guid.NewGuid(), new() { AcceptContract = true, ContractVersion = version, ShopName = " ", LegalName = "Name" }, context, default), 400);
await Reject(async () => await new GoogleIdentityVerifier(configuration).VerifyAsync("untrusted-token", default), 503);
var repository = new AuthRepositoryStub();
var sessions = DispatchProxy.Create<IAccountManagementRepository, SessionRepositoryStub>();
var auth = new AuthService(repository, sessions, configuration);
var registered = await auth.RegisterAsync(new RegisterRequest { Role = "merchant", AcceptTerms = true, Email = "new@example.test", Username = "new_user", DisplayName = "New user", Password = "CheckOnly@123", ConfirmPassword = "CheckOnly@123" }, default);
Assert(registered.Data?.Role == "Shopper" && repository.CreatedMerchant == false, "Public registration must not grant Merchant.");
Assert(repository.RequestedRole == "Shopper", "Public registration must select Shopper role.");
var response = await auth.LoginAsync(new LoginRequest { Email = "existing@example.test", Password = "CheckOnly@123", RememberMe = true }, context, default);
Assert(response.StatusCode == 200 && response.Data?.Role == "Merchant", "Existing merchant can sign in.");
var jwt = new JwtSecurityTokenHandler().ReadJwtToken(response.Data!.AccessToken);
Assert(jwt.Claims.Single(x => x.Type == "Role").Value == "Merchant", "JWT role matches database role.");
var session = ((SessionRepositoryStub)(object)sessions).LastSession!;
Assert((session.ExpiresAt - session.CreatedAt).TotalDays == 30, "Remember-me lifetime remains 30 days.");
repository.Current = repository.Current with { Status = "blocked" };
var blocked = await auth.CreateSessionAsync(repository.Current.PublicId, context, default);
Assert(blocked.StatusCode == 403 && blocked.Data is null, "Blocked user cannot receive Google/enrollment session.");
Console.WriteLine("PASS: 9 onboarding/auth checks; no database or external Google account accessed.");

static void Assert(bool valid, string message) { if (!valid) throw new Exception(message); }
static async Task Reject(Func<Task> action, int code)
{
    try { await action(); throw new Exception($"Expected HTTP {code} rejection."); }
    catch (OnboardingException error) { Assert(error.StatusCode == code, $"Expected HTTP {code}."); }
}

public class SessionRepositoryStub : DispatchProxy
{
    public UserSession? LastSession { get; private set; }
    protected override object? Invoke(MethodInfo? method, object?[]? args)
    {
        if (method?.Name != nameof(IAccountManagementRepository.CreateSessionAsync)) throw new NotSupportedException(method?.Name);
        LastSession = (UserSession)args![0]!;
        return Task.CompletedTask;
    }
}

public sealed class AuthRepositoryStub : IAuthRepository
{
    public AuthUser Current { get; set; } = new(1, Guid.NewGuid(), "existing@example.test", BCrypt.Net.BCrypt.HashPassword("CheckOnly@123"), "active", "Existing", null, "Merchant");
    public string? RequestedRole { get; private set; }
    public bool? CreatedMerchant { get; private set; }
    public Task<AuthUser?> FindByEmailAsync(string email, CancellationToken ct) => Task.FromResult<AuthUser?>(Current);
    public Task<AuthUser?> FindByPublicIdAsync(Guid id, CancellationToken ct) => Task.FromResult<AuthUser?>(Current);
    public Task<AuthUser?> FindByGoogleSubjectAsync(string googleSubject, CancellationToken ct) => Task.FromResult<AuthUser?>(Current);
    public Task<bool> LinkGoogleSubjectAsync(string email, string googleSubject, CancellationToken ct) => Task.FromResult(true);
    public Task<AuthUser?> FindByFacebookSubjectAsync(string facebookSubject, CancellationToken ct) => Task.FromResult<AuthUser?>(Current);
    public Task<bool> EmailExistsAsync(string email, CancellationToken ct) => Task.FromResult(false);
    public Task<bool> UsernameExistsAsync(string username, CancellationToken ct) => Task.FromResult(false);
    public Task<Role?> FindRoleByCodeAsync(string role, CancellationToken ct) { RequestedRole = role; return Task.FromResult<Role?>(new Role { Id = 1, Code = role }); }
    public Task<bool> CreateAccountAsync(User user, UserProfile profile, int role, bool merchant, CancellationToken ct) { CreatedMerchant = merchant; return Task.FromResult(true); }
}
