using System.Security.Claims;
using FashionAI.Core.Contracts.Admin;

namespace FashionAI.API.Authorization;

public static class AdminDashboardAuthorization
{
    public static async Task<bool> IsAdminAsync(
        HttpContext context,
        int userId,
        IAdminDashboardService adminService,
        CancellationToken cancellationToken)
    {
        if (context.User.IsInRole("admin") ||
            context.User.IsInRole("Admin") ||
            context.User.HasClaim(ClaimTypes.Role, "admin") ||
            context.User.HasClaim(ClaimTypes.Role, "Admin") ||
            context.User.HasClaim("role", "admin"))
        {
            return true;
        }

        return await adminService.IsAdminUserAsync(userId, cancellationToken);
    }
}

