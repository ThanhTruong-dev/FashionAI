using FashionAI.Core.DTOs.Admin;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Repositories;

public sealed class AdminAccountManagementRepository(AppDbContext dbContext) : IAdminAccountManagementRepository
{
    public async Task<AdminAccountsResponse> GetAccountsAsync(
        GetAdminAccountsRequest request,
        CancellationToken cancellationToken)
    {
        var usersQuery = dbContext.Users.AsNoTracking().AsQueryable();

        if (!string.IsNullOrWhiteSpace(request.Search))
        {
            var search = request.Search.Trim();
            usersQuery = usersQuery.Where(user => user.Email.Contains(search)
                || dbContext.UserProfiles.Any(profile => profile.UserId == user.Id && profile.DisplayName.Contains(search))
                || dbContext.Merchants.Any(merchant => merchant.OwnerUserId == user.Id && merchant.ShopName.Contains(search)));
        }

        if (!string.IsNullOrWhiteSpace(request.Role))
        {
            var roleCode = request.Role.Trim().ToLower();
            usersQuery = usersQuery.Where(user => dbContext.UserRoles.Any(userRole =>
                userRole.UserId == user.Id && userRole.Role.Code.ToLower() == roleCode));
        }

        if (!string.IsNullOrWhiteSpace(request.UserStatus))
        {
            var userStatus = request.UserStatus.Trim().ToLower();
            usersQuery = usersQuery.Where(user => user.Status.ToLower() == userStatus);
        }

        if (!string.IsNullOrWhiteSpace(request.MerchantStatus))
        {
            var merchantStatus = request.MerchantStatus.Trim().ToLower();
            usersQuery = usersQuery.Where(user => dbContext.Merchants.Any(merchant =>
                merchant.OwnerUserId == user.Id && merchant.Status.ToLower() == merchantStatus));
        }

        var totalCount = await usersQuery.CountAsync(cancellationToken);
        var offset = Math.Min((long)(request.Page - 1) * request.PageSize, int.MaxValue);
        var pageUsers = await usersQuery
            .OrderByDescending(user => user.CreatedAt)
            .ThenByDescending(user => user.Id)
            .Skip((int)offset)
            .Take(request.PageSize)
            .Select(user => new { user.Id, user.Email, user.Status, user.CreatedAt })
            .ToListAsync(cancellationToken);

        var pageUserIds = pageUsers.Select(user => user.Id).ToArray();
        var profileNames = await dbContext.UserProfiles.AsNoTracking()
            .Where(profile => pageUserIds.Contains(profile.UserId))
            .ToDictionaryAsync(profile => profile.UserId, profile => profile.DisplayName, cancellationToken);
        var merchants = await dbContext.Merchants.AsNoTracking()
            .Where(merchant => pageUserIds.Contains(merchant.OwnerUserId))
            .OrderBy(merchant => merchant.Id)
            .Select(merchant => new { merchant.Id, merchant.OwnerUserId, merchant.ShopName, merchant.Status })
            .ToListAsync(cancellationToken);
        var merchantByOwner = merchants.GroupBy(merchant => merchant.OwnerUserId)
            .ToDictionary(group => group.Key, group => group.First());
        var roles = await dbContext.UserRoles.AsNoTracking()
            .Where(userRole => pageUserIds.Contains(userRole.UserId))
            .Select(userRole => new { userRole.UserId, userRole.Role.Code })
            .ToListAsync(cancellationToken);
        var rolesByUser = roles.GroupBy(role => role.UserId)
            .ToDictionary(group => group.Key, group => group.Select(role => role.Code).Distinct().Order().ToList());

        var items = pageUsers.Select(user =>
        {
            merchantByOwner.TryGetValue(user.Id, out var merchant);
            profileNames.TryGetValue(user.Id, out var displayName);
            rolesByUser.TryGetValue(user.Id, out var userRoles);
            return new AdminAccountListItemDto
            {
                UserId = user.Id,
                DisplayName = string.IsNullOrWhiteSpace(displayName) ? user.Email : displayName,
                Email = user.Email,
                Roles = userRoles ?? [],
                UserStatus = user.Status,
                CreatedAt = user.CreatedAt,
                MerchantId = merchant?.Id,
                ShopName = merchant?.ShopName,
                MerchantStatus = merchant?.Status
            };
        }).ToList();

        var summary = new AdminAccountSummaryDto
        {
            TotalAccountsCount = await dbContext.Users.CountAsync(cancellationToken),
            ShopperCount = await CountUsersWithRoleAsync("Shopper", cancellationToken),
            MerchantCount = await CountUsersWithRoleAsync("Merchant", cancellationToken),
            AdminCount = await CountUsersWithRoleAsync("Admin", cancellationToken),
            PendingMerchantVerificationCount = await dbContext.Merchants.CountAsync(merchant =>
                merchant.Status.ToLower() == "pending" || merchant.Status.ToLower() == "needs_more_info", cancellationToken),
            LockedAccountsCount = await dbContext.Users.CountAsync(user => user.Status.ToLower() == "locked", cancellationToken),
            LockedShopperCount = await dbContext.Users.CountAsync(user => user.Status.ToLower() == "locked"
                && dbContext.UserRoles.Any(userRole => userRole.UserId == user.Id && userRole.Role.Code.ToLower() == "shopper"), cancellationToken),
            LockedMerchantCount = await dbContext.Users.CountAsync(user => user.Status.ToLower() == "locked"
                && dbContext.UserRoles.Any(userRole => userRole.UserId == user.Id && userRole.Role.Code.ToLower() == "merchant"), cancellationToken)
        };

        return new AdminAccountsResponse
        {
            Summary = summary,
            Items = items,
            Page = request.Page,
            PageSize = request.PageSize,
            TotalCount = totalCount
        };
    }

    public async Task<AdminAccountDetailsResponse?> GetAccountDetailsAsync(int userId, CancellationToken cancellationToken)
    {
        var user = await dbContext.Users.AsNoTracking()
            .Where(item => item.Id == userId)
            .Select(item => new { item.Id, item.Email, item.Status, item.CreatedAt })
            .SingleOrDefaultAsync(cancellationToken);
        if (user is null) return null;

        var displayName = await dbContext.UserProfiles.AsNoTracking()
            .Where(profile => profile.UserId == userId)
            .Select(profile => profile.DisplayName)
            .FirstOrDefaultAsync(cancellationToken);
        var roles = await dbContext.UserRoles.AsNoTracking()
            .Where(userRole => userRole.UserId == userId)
            .Select(userRole => userRole.Role.Code)
            .Distinct()
            .Order()
            .ToListAsync(cancellationToken);
        var merchant = await dbContext.Merchants.AsNoTracking()
            .Where(item => item.OwnerUserId == userId)
            .OrderBy(item => item.Id)
            .Select(item => new { item.Id, item.OwnerUserId, item.ShopName, item.Description, item.Status })
            .FirstOrDefaultAsync(cancellationToken);
        var actionQuery = dbContext.AdminModerationActions.AsNoTracking()
            .Where(action => action.TargetUserId == userId || (merchant != null && action.MerchantId == merchant.Id));
        var recentActions = await actionQuery
            .OrderByDescending(action => action.CreatedAt)
            .Take(10)
            .Select(action => new AdminModerationHistoryItemDto
            {
                ActionId = action.Id,
                AdminUserId = action.AdminUserId,
                TargetUserId = action.TargetUserId,
                MerchantId = action.MerchantId,
                Action = action.Action,
                Reason = action.Reason,
                CreatedAt = action.CreatedAt
            })
            .ToListAsync(cancellationToken);

        var account = new AdminAccountListItemDto
        {
            UserId = user.Id,
            DisplayName = string.IsNullOrWhiteSpace(displayName) ? user.Email : displayName,
            Email = user.Email,
            Roles = roles,
            UserStatus = user.Status,
            CreatedAt = user.CreatedAt,
            MerchantId = merchant?.Id,
            ShopName = merchant?.ShopName,
            MerchantStatus = merchant?.Status
        };

        return new AdminAccountDetailsResponse
        {
            Account = account,
            MerchantVerification = merchant is null ? null : new MerchantVerificationDetailsDto
            {
                MerchantId = merchant.Id,
                OwnerUserId = merchant.OwnerUserId,
                ShopName = merchant.ShopName,
                Description = merchant.Description,
                Status = merchant.Status
            },
            RecentModerationActions = recentActions
        };
    }

    public async Task<AdminManagementOperationResult<AdminModerationActionResponse>> ReviewMerchantVerificationAsync(
        int adminUserId,
        int merchantId,
        ReviewMerchantVerificationRequest request,
        CancellationToken cancellationToken)
    {
        var merchant = await dbContext.Merchants.SingleOrDefaultAsync(item => item.Id == merchantId, cancellationToken);
        if (merchant is null)
            return Failure<AdminModerationActionResponse>("Merchant not found.", AdminManagementError.NotFound);

        if (!merchant.Status.Equals("pending", StringComparison.OrdinalIgnoreCase)
            && !merchant.Status.Equals("needs_more_info", StringComparison.OrdinalIgnoreCase))
            return Failure<AdminModerationActionResponse>("Only pending merchant applications can be reviewed.", AdminManagementError.Conflict);

        var previousStatus = merchant.Status;
        var decision = request.Decision.ToLowerInvariant();
        merchant.Status = decision == "approve" ? "verified" : "needs_more_info";
        var actionName = decision == "approve" ? "approve_merchant" : "request_merchant_changes";
        var createdAt = DateTime.UtcNow;
        var action = new AdminModerationAction
        {
            AdminUserId = adminUserId,
            TargetUserId = merchant.OwnerUserId,
            MerchantId = merchant.Id,
            Action = actionName,
            Reason = request.Note?.Trim(),
            CreatedAt = createdAt
        };
        dbContext.AdminModerationActions.Add(action);
        await dbContext.SaveChangesAsync(cancellationToken);

        return Success(new AdminModerationActionResponse
        {
            ActionId = action.Id,
            AdminUserId = adminUserId,
            TargetUserId = merchant.OwnerUserId,
            MerchantId = merchant.Id,
            Action = action.Action,
            Reason = action.Reason,
            PreviousStatus = previousStatus,
            CurrentStatus = merchant.Status,
            CreatedAt = action.CreatedAt
        });
    }

    public async Task<AdminManagementOperationResult<AdminModerationActionResponse>> ChangeAccountStatusAsync(
        int adminUserId,
        int targetUserId,
        ChangeAccountStatusRequest request,
        CancellationToken cancellationToken)
    {
        if (adminUserId == targetUserId)
            return Failure<AdminModerationActionResponse>("Administrators cannot change their own account status.", AdminManagementError.Forbidden);

        var user = await dbContext.Users.SingleOrDefaultAsync(item => item.Id == targetUserId, cancellationToken);
        if (user is null)
            return Failure<AdminModerationActionResponse>("Account not found.", AdminManagementError.NotFound);

        var isAdmin = await dbContext.UserRoles.AnyAsync(userRole => userRole.UserId == targetUserId
            && userRole.Role.Code.ToLower() == "admin", cancellationToken);
        if (isAdmin)
            return Failure<AdminModerationActionResponse>("Administrator accounts cannot be locked from this screen.", AdminManagementError.Forbidden);

        var actionName = request.Action.ToLowerInvariant();
        var expectedStatus = actionName == "lock" ? "active" : "locked";
        if (!user.Status.Equals(expectedStatus, StringComparison.OrdinalIgnoreCase))
        {
            var message = actionName == "lock" ? "Account is not active." : "Account is not locked.";
            return Failure<AdminModerationActionResponse>(message, AdminManagementError.Conflict);
        }

        var previousStatus = user.Status;
        user.Status = actionName == "lock" ? "locked" : "active";
        var merchant = await dbContext.Merchants.AsNoTracking()
            .Where(item => item.OwnerUserId == targetUserId)
            .OrderBy(item => item.Id)
            .Select(item => new { item.Id })
            .FirstOrDefaultAsync(cancellationToken);
        var createdAt = DateTime.UtcNow;
        var action = new AdminModerationAction
        {
            AdminUserId = adminUserId,
            TargetUserId = targetUserId,
            MerchantId = merchant?.Id,
            Action = actionName == "lock" ? "lock_account" : "unlock_account",
            Reason = request.Reason.Trim(),
            CreatedAt = createdAt
        };
        dbContext.AdminModerationActions.Add(action);
        await dbContext.SaveChangesAsync(cancellationToken);

        return Success(new AdminModerationActionResponse
        {
            ActionId = action.Id,
            AdminUserId = adminUserId,
            TargetUserId = targetUserId,
            MerchantId = merchant?.Id,
            Action = action.Action,
            Reason = action.Reason,
            PreviousStatus = previousStatus,
            CurrentStatus = user.Status,
            CreatedAt = action.CreatedAt
        });
    }

    private async Task<int> CountUsersWithRoleAsync(string roleCode, CancellationToken cancellationToken) =>
        await dbContext.UserRoles.AsNoTracking()
            .Where(userRole => userRole.Role.Code.ToLower() == roleCode.ToLower())
            .Select(userRole => userRole.UserId)
            .Distinct()
            .CountAsync(cancellationToken);

    private static AdminManagementOperationResult<T> Success<T>(T data) => new(data, null);

    private static AdminManagementOperationResult<T> Failure<T>(string error, AdminManagementError errorType) =>
        new(default, error, errorType);
}
