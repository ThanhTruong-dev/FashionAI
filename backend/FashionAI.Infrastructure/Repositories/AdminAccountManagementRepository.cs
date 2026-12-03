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
        CancellationToken cancellationToken,
        int? actorUserId = null)
    {
        var usersQuery = dbContext.Users.AsNoTracking()
            .Where(user => user.Status.ToLower() != "deleted");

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
            if (roleCode == "superadmin")
            {
                usersQuery = usersQuery.Where(user => dbContext.UserRoles.Any(userRole =>
                    userRole.UserId == user.Id && userRole.Role.Code.ToLower() == "superadmin"));
            }
            else if (roleCode == "admin")
            {
                usersQuery = usersQuery.Where(user =>
                    dbContext.UserRoles.Any(userRole => userRole.UserId == user.Id && userRole.Role.Code.ToLower() == "admin")
                    && !dbContext.UserRoles.Any(userRole => userRole.UserId == user.Id && userRole.Role.Code.ToLower() == "superadmin"));
            }
            else
            {
                usersQuery = usersQuery.Where(user => dbContext.UserRoles.Any(userRole =>
                    userRole.UserId == user.Id && userRole.Role.Code.ToLower() == roleCode));
            }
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
            TotalAccountsCount = await dbContext.Users.CountAsync(user => user.Status.ToLower() != "deleted", cancellationToken),
            ShopperCount = await CountUsersWithRoleAsync("Shopper", cancellationToken),
            MerchantCount = await CountUsersWithRoleAsync("Merchant", cancellationToken),
            AdminCount = await dbContext.UserRoles.AsNoTracking()
                .Where(userRole => (userRole.Role.Code.ToLower() == "admin" || userRole.Role.Code.ToLower() == "superadmin")
                    && userRole.User.Status.ToLower() != "deleted")
                .Select(userRole => userRole.UserId)
                .Distinct()
                .CountAsync(cancellationToken),
            PendingMerchantVerificationCount = await dbContext.Merchants.CountAsync(merchant =>
                merchant.Status.ToLower() == "pending" || merchant.Status.ToLower() == "needs_more_info", cancellationToken),
            LockedAccountsCount = await dbContext.Users.CountAsync(user => user.Status.ToLower() == "locked", cancellationToken),
            LockedShopperCount = await dbContext.Users.CountAsync(user => user.Status.ToLower() == "locked"
                && dbContext.UserRoles.Any(userRole => userRole.UserId == user.Id && userRole.Role.Code.ToLower() == "shopper"), cancellationToken),
            LockedMerchantCount = await dbContext.Users.CountAsync(user => user.Status.ToLower() == "locked"
                && dbContext.UserRoles.Any(userRole => userRole.UserId == user.Id && userRole.Role.Code.ToLower() == "merchant"), cancellationToken)
        };

        var isCurrentUserSuperAdmin = actorUserId.HasValue && await IsSuperAdminAsync(actorUserId.Value, cancellationToken);

        return new AdminAccountsResponse
        {
            Summary = summary,
            Items = items,
            Page = request.Page,
            PageSize = request.PageSize,
            TotalCount = totalCount,
            IsCurrentUserSuperAdmin = isCurrentUserSuperAdmin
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
        var merchant = await dbContext.Merchants.AsNoTracking().SingleOrDefaultAsync(item => item.Id == merchantId, cancellationToken);
        if (merchant is null)
            return Failure<AdminModerationActionResponse>("Merchant not found.", AdminManagementError.NotFound);

        if (!merchant.Status.Equals("pending", StringComparison.OrdinalIgnoreCase)
            && !merchant.Status.Equals("needs_more_info", StringComparison.OrdinalIgnoreCase))
            return Failure<AdminModerationActionResponse>("Only pending merchant applications can be reviewed.", AdminManagementError.Conflict);

        var previousStatus = merchant.Status;
        var (newStatus, actionName) = request.Decision switch
        {
            "approve" => ("verified", "approve_merchant"),
            "request_changes" => ("needs_more_info", "request_merchant_changes"),
            "reject" => ("rejected", "reject_merchant"),
            _ => ("", "")
        };
        if (newStatus == "" || (request.Decision != "approve" && string.IsNullOrWhiteSpace(request.Note)))
            return Failure<AdminModerationActionResponse>("Quyết định hoặc ghi chú xét duyệt không hợp lệ.", AdminManagementError.Validation);

        await using var transaction = await dbContext.Database.BeginTransactionAsync(cancellationToken);
        var changed = await dbContext.Merchants.Where(x => x.Id == merchantId && x.Status == previousStatus)
            .ExecuteUpdateAsync(update => update.SetProperty(x => x.Status, newStatus), cancellationToken);
        if (changed == 0)
            return Failure<AdminModerationActionResponse>("Hồ sơ đã được xét duyệt. Hãy tải lại.", AdminManagementError.Conflict);

        if (request.Decision == "approve")
        {
            if (!await dbContext.CatalogStoreSettings.AnyAsync(s => s.MerchantId == merchant.Id, cancellationToken))
            {
                var defaults = await dbContext.CatalogStoreSettings.SingleAsync(s => s.Id == 1, cancellationToken);
                dbContext.CatalogStoreSettings.Add(new CatalogStoreSettings
                {
                    MerchantId = merchant.Id,
                    StoreName = merchant.ShopName.Length <= 150 ? merchant.ShopName : merchant.ShopName[..150],
                    LowStockThreshold = defaults.LowStockThreshold,
                    RecommendationLimit = defaults.RecommendationLimit
                });
            }
            var merchantRoleId = await dbContext.Roles.Where(x => x.Code == "Merchant").Select(x => x.Id).SingleAsync(cancellationToken);
            if (!await dbContext.UserRoles.AnyAsync(x => x.UserId == merchant.OwnerUserId && x.RoleId == merchantRoleId, cancellationToken))
                dbContext.UserRoles.Add(new UserRole { UserId = merchant.OwnerUserId, RoleId = merchantRoleId });
        }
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

        await transaction.CommitAsync(cancellationToken);
        return Success(new AdminModerationActionResponse
        {
            ActionId = action.Id,
            AdminUserId = adminUserId,
            TargetUserId = merchant.OwnerUserId,
            MerchantId = merchant.Id,
            Action = action.Action,
            Reason = action.Reason,
            PreviousStatus = previousStatus,
            CurrentStatus = newStatus,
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
            return Failure<AdminModerationActionResponse>("Không thể tự thay đổi trạng thái tài khoản của chính mình.", AdminManagementError.Forbidden);

        var user = await dbContext.Users.SingleOrDefaultAsync(item => item.Id == targetUserId && item.Status.ToLower() != "deleted", cancellationToken);
        if (user is null)
            return Failure<AdminModerationActionResponse>("Không tìm thấy tài khoản.", AdminManagementError.NotFound);

        var targetIsSuperAdmin = await IsSuperAdminAsync(targetUserId, cancellationToken);
        if (targetIsSuperAdmin)
            return Failure<AdminModerationActionResponse>("Không thể khóa hoặc thay đổi trạng thái tài khoản Super Admin.", AdminManagementError.Forbidden);

        var targetIsAdmin = await dbContext.UserRoles.AnyAsync(userRole => userRole.UserId == targetUserId
            && userRole.Role.Code.ToLower() == "admin", cancellationToken);
        if (targetIsAdmin)
        {
            var actorIsSuperAdmin = await IsSuperAdminAsync(adminUserId, cancellationToken);
            if (!actorIsSuperAdmin)
                return Failure<AdminModerationActionResponse>("Chỉ Super Admin mới có quyền khóa hoặc mở khóa tài khoản Admin khác.", AdminManagementError.Forbidden);
        }

        var actionName = request.Action.ToLowerInvariant();
        var expectedStatus = actionName == "lock" ? "active" : "locked";
        if (!user.Status.Equals(expectedStatus, StringComparison.OrdinalIgnoreCase))
        {
            var message = actionName == "lock" ? "Tài khoản hiện không ở trạng thái hoạt động." : "Tài khoản hiện không bị khóa.";
            return Failure<AdminModerationActionResponse>(message, AdminManagementError.Conflict);
        }

        var previousStatus = user.Status;
        user.Status = actionName == "lock" ? "locked" : "active";
        var now = DateTime.UtcNow;
        if (actionName == "lock")
        {
            await dbContext.UserSessions
                .Where(session => session.UserId == targetUserId && session.RevokedAt == null)
                .ExecuteUpdateAsync(update => update.SetProperty(session => session.RevokedAt, now), cancellationToken);
        }

        var merchant = await dbContext.Merchants.AsNoTracking()
            .Where(item => item.OwnerUserId == targetUserId)
            .OrderBy(item => item.Id)
            .Select(item => new { item.Id })
            .FirstOrDefaultAsync(cancellationToken);
        var action = new AdminModerationAction
        {
            AdminUserId = adminUserId,
            TargetUserId = targetUserId,
            MerchantId = merchant?.Id,
            Action = actionName == "lock" ? "lock_account" : "unlock_account",
            Reason = request.Reason.Trim(),
            CreatedAt = now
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

    public async Task<AdminManagementOperationResult<AdminAccountListItemDto>> CreateAdminAccountAsync(
        int actorUserId,
        CreateAdminAccountRequest request,
        CancellationToken cancellationToken)
    {
        if (!await IsSuperAdminAsync(actorUserId, cancellationToken))
            return Failure<AdminAccountListItemDto>("Chỉ Super Admin mới có quyền thêm tài khoản Admin mới.", AdminManagementError.Forbidden);

        var email = request.Email.Trim().ToLowerInvariant();
        var username = request.Username.Trim().ToLowerInvariant();
        var displayName = request.DisplayName.Trim();

        if (await dbContext.Users.AsNoTracking().AnyAsync(u => u.Email.ToLower() == email, cancellationToken))
            return Failure<AdminAccountListItemDto>("Email này đã được sử dụng cho một tài khoản khác.", AdminManagementError.Conflict);

        if (await dbContext.Users.AsNoTracking().AnyAsync(u => u.Username.ToLower() == username, cancellationToken))
            return Failure<AdminAccountListItemDto>("Tên đăng nhập này đã được sử dụng.", AdminManagementError.Conflict);

        var adminRole = await dbContext.Roles.AsNoTracking()
            .FirstOrDefaultAsync(role => role.Code.ToLower() == "admin", cancellationToken);
        if (adminRole is null)
            return Failure<AdminAccountListItemDto>("Hệ thống chưa có vai trò Admin.", AdminManagementError.Validation);

        var now = DateTime.UtcNow;
        await using var transaction = await dbContext.Database.BeginTransactionAsync(cancellationToken);
        var user = new User
        {
            PublicId = Guid.NewGuid(),
            Username = username,
            Email = email,
            PasswordHash = BCrypt.Net.BCrypt.HashPassword(request.Password),
            Status = "active",
            IsEmailVerified = true,
            CreatedAt = now
        };
        dbContext.Users.Add(user);
        await dbContext.SaveChangesAsync(cancellationToken);

        dbContext.UserProfiles.Add(new UserProfile
        {
            UserId = user.Id,
            DisplayName = displayName
        });
        dbContext.UserRoles.Add(new UserRole
        {
            UserId = user.Id,
            RoleId = adminRole.Id
        });
        dbContext.AdminModerationActions.Add(new AdminModerationAction
        {
            AdminUserId = actorUserId,
            TargetUserId = user.Id,
            Action = "create_admin",
            Reason = $"Tạo tài khoản Admin mới ({email}) bởi Super Admin.",
            CreatedAt = now
        });

        await dbContext.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);

        return Success(new AdminAccountListItemDto
        {
            UserId = user.Id,
            DisplayName = displayName,
            Email = email,
            Roles = ["Admin"],
            UserStatus = user.Status,
            CreatedAt = user.CreatedAt
        });
    }

    public async Task<AdminManagementOperationResult<AdminModerationActionResponse>> DeleteAdminAccountAsync(
        int actorUserId,
        int targetUserId,
        CancellationToken cancellationToken)
    {
        if (!await IsSuperAdminAsync(actorUserId, cancellationToken))
            return Failure<AdminModerationActionResponse>("Chỉ Super Admin mới có quyền xóa tài khoản Admin.", AdminManagementError.Forbidden);

        if (actorUserId == targetUserId)
            return Failure<AdminModerationActionResponse>("Bạn không thể tự xóa tài khoản Super Admin của chính mình.", AdminManagementError.Forbidden);

        var user = await dbContext.Users.SingleOrDefaultAsync(item => item.Id == targetUserId && item.Status.ToLower() != "deleted", cancellationToken);
        if (user is null)
            return Failure<AdminModerationActionResponse>("Không tìm thấy tài khoản Admin cần xóa.", AdminManagementError.NotFound);

        if (await IsSuperAdminAsync(targetUserId, cancellationToken))
            return Failure<AdminModerationActionResponse>("Không thể xóa tài khoản Super Admin.", AdminManagementError.Forbidden);

        var targetRoles = await dbContext.UserRoles
            .Where(ur => ur.UserId == targetUserId)
            .Include(ur => ur.Role)
            .ToListAsync(cancellationToken);
        var isTargetAdmin = targetRoles.Any(ur => ur.Role.Code.Equals("Admin", StringComparison.OrdinalIgnoreCase));
        if (!isTargetAdmin)
            return Failure<AdminModerationActionResponse>("Chức năng này chỉ dùng để xóa tài khoản Admin.", AdminManagementError.Validation);

        var previousStatus = user.Status;
        var originalEmail = user.Email;
        var now = DateTime.UtcNow;

        await using var transaction = await dbContext.Database.BeginTransactionAsync(cancellationToken);

        await dbContext.UserSessions
            .Where(session => session.UserId == targetUserId && session.RevokedAt == null)
            .ExecuteUpdateAsync(update => update.SetProperty(session => session.RevokedAt, now), cancellationToken);

        if (targetRoles.Count > 0)
            dbContext.UserRoles.RemoveRange(targetRoles);

        var archivedPrefix = $"deleted_{targetUserId}_{now:yyyyMMddHHmmss}_";
        user.Status = "deleted";
        user.Email = $"{archivedPrefix}{user.Email}" is { Length: > 254 } longEmail ? longEmail[..254] : $"{archivedPrefix}{user.Email}";
        user.Username = $"{archivedPrefix}{user.Username}" is { Length: > 50 } longUsername ? longUsername[..50] : $"{archivedPrefix}{user.Username}";

        var action = new AdminModerationAction
        {
            AdminUserId = actorUserId,
            TargetUserId = targetUserId,
            Action = "delete_admin",
            Reason = $"Xóa tài khoản Admin ({originalEmail}) bởi Super Admin.",
            CreatedAt = now
        };
        dbContext.AdminModerationActions.Add(action);

        await dbContext.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);

        return Success(new AdminModerationActionResponse
        {
            ActionId = action.Id,
            AdminUserId = actorUserId,
            TargetUserId = targetUserId,
            Action = action.Action,
            Reason = action.Reason,
            PreviousStatus = previousStatus,
            CurrentStatus = "deleted",
            CreatedAt = action.CreatedAt
        });
    }

    private Task<bool> IsSuperAdminAsync(int userId, CancellationToken cancellationToken) =>
        dbContext.UserRoles.AsNoTracking()
            .AnyAsync(userRole => userRole.UserId == userId
                && userRole.Role.Code.ToLower() == "superadmin"
                && userRole.User.Status.ToLower() != "deleted", cancellationToken);

    private async Task<int> CountUsersWithRoleAsync(string roleCode, CancellationToken cancellationToken) =>
        await dbContext.UserRoles.AsNoTracking()
            .Where(userRole => userRole.Role.Code.ToLower() == roleCode.ToLower()
                && userRole.User.Status.ToLower() != "deleted")
            .Select(userRole => userRole.UserId)
            .Distinct()
            .CountAsync(cancellationToken);

    private static AdminManagementOperationResult<T> Success<T>(T data) => new(data, null);

    private static AdminManagementOperationResult<T> Failure<T>(string error, AdminManagementError errorType) =>
        new(default, error, errorType);
}
