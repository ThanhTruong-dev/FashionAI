using System.Security.Claims;

namespace FashionAI.API.Authorization;

public static class AuthenticatedUserResolver
{
    public static int? GetUserId(ClaimsPrincipal? principal)
    {
        if (principal?.Identity?.IsAuthenticated != true) return null;

        var claimValues = new[]
        {
            principal.FindFirst("user_id")?.Value,
            principal.FindFirst("UserId")?.Value,
            principal.FindFirst(ClaimTypes.NameIdentifier)?.Value,
            principal.FindFirst("sub")?.Value
        };

        foreach (var claimValue in claimValues)
        {
            if (int.TryParse(claimValue, out var userId) && userId > 0)
                return userId;
        }

        return null;
    }

    public static int? GetUserId(HttpContext? context) => GetUserId(context?.User);

    public static bool TryGetUserId(ClaimsPrincipal? principal, out int userId)
    {
        var id = GetUserId(principal);
        if (id.HasValue)
        {
            userId = id.Value;
            return true;
        }

        userId = 0;
        return false;
    }

    public static bool TryGetUserId(HttpContext? context, out int userId) =>
        TryGetUserId(context?.User, out userId);

    public static bool TryGetPublicId(ClaimsPrincipal? principal, out Guid publicId)
    {
        var value = principal?.FindFirst("UserId")?.Value ?? principal?.FindFirst("sub")?.Value;
        return Guid.TryParse(value, out publicId);
    }

    public static bool TryGetIdentity(ClaimsPrincipal? principal, out Guid userId, out Guid sessionId)
    {
        var hasUserId = TryGetPublicId(principal, out userId);
        var hasSessionId = Guid.TryParse(principal?.FindFirst("SessionId")?.Value, out sessionId);
        return hasUserId && hasSessionId;
    }
}
