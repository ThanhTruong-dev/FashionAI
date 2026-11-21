using System.Data;
using System.Security.Cryptography;
using System.Text;
using FashionAI.Core.DTOs.Auth;
using FashionAI.Core.DTOs;
using FashionAI.Core.Entities;
using FashionAI.Core.Interfaces;
using FashionAI.Infrastructure.Data;
using Microsoft.EntityFrameworkCore;

namespace FashionAI.Infrastructure.Services;

public sealed class IdentityOnboardingService(AppDbContext db, IGoogleIdentityVerifier google, IAuthService auth) : IIdentityOnboardingService
{
    private const string ContractVersion = "studio-2026-11-12-v1";
    private const string ContractText = """
        THỎA THUẬN SỬ DỤNG STUDIO NHÀ BÁN HÀNG

        1. Tài khoản: Bạn đăng ký Studio bằng chính tài khoản FashionAI hiện có và tiếp tục sử dụng các chức năng người dùng, cộng đồng và AI Stylist.
        2. Thông tin đăng ký: Người đăng ký xác nhận tên người đại diện, số điện thoại và tên cửa hàng là chính xác, có quyền đại diện cho cửa hàng.
        3. Sản phẩm và nội dung: Nhà bán hàng chịu trách nhiệm về tính chính xác của giá, mô tả, liên kết mua hàng, quyền sử dụng hình ảnh và quyền sở hữu trí tuệ. Không đăng hàng cấm, hàng giả hoặc nội dung gây hiểu nhầm.
        4. Studio: Nhà bán hàng có thể quản lý danh mục, trạng thái sản phẩm và chiến dịch. Đăng ký Studio không đồng nghĩa với cửa hàng đã được FashionAI xác minh.
        5. Chiến dịch và chi phí: Việc chấp thuận thỏa thuận này không tự tạo chiến dịch hay phát sinh thanh toán. Ngân sách và điều kiện từng chiến dịch được trình bày riêng trước khi xác nhận.
        6. Dữ liệu và bảo mật: Giữ an toàn tài khoản, không chia sẻ thông tin đăng nhập. FashionAI lưu thông tin đăng ký và bằng chứng chấp thuận để vận hành Studio và xử lý yêu cầu liên quan.
        7. Xử lý vi phạm: Nội dung hoặc quyền sử dụng Studio có thể bị hạn chế theo chính sách nền tảng. Nhà bán hàng có thể liên hệ hỗ trợ để yêu cầu giải thích và xem xét.
        8. Chấp thuận: Khi chọn đồng ý và gửi đăng ký, bạn xác nhận đã đọc thỏa thuận. Phiên bản, nội dung, người chấp thuận và thời điểm được lưu để tra cứu lại trong hồ sơ.
        """;

    public MerchantContractDto GetContract() => new(ContractVersion, "Thỏa thuận sử dụng Studio nhà bán hàng", ContractText);

    public async Task<LoginResult> GoogleSignInAsync(GoogleSignInRequest request, LoginSessionContext session, CancellationToken cancellationToken)
    {
        var identity = await google.VerifyAsync(request.Credential, cancellationToken);
        var linkedUsers = await db.Users.AsNoTracking()
            .Where(x => x.GoogleSubject == identity.Subject ||
                        db.ExternalLogins.Any(login => login.UserId == x.Id && login.Provider == "Google" && login.Subject == identity.Subject))
            .Select(x => x.PublicId)
            .Take(2)
            .ToListAsync(cancellationToken);
        if (linkedUsers.Count > 1)
            throw new OnboardingException(409, "Tài khoản Google đang xung đột liên kết. Vui lòng liên hệ hỗ trợ.");
        if (linkedUsers.Count == 1)
            return await auth.CreateSessionAsync(linkedUsers[0], session, cancellationToken);
        if (!request.AcceptTerms) throw new OnboardingException(400, "Vui lòng đồng ý điều khoản và chính sách quyền riêng tư để tạo tài khoản.");
        // An email match alone never links a Google identity to an existing account.
        if (await db.Users.AnyAsync(x => x.Email == identity.Email, cancellationToken))
            throw new OnboardingException(409, "Email đã có tài khoản FashionAI. Hãy đăng nhập bằng mật khẩu rồi liên kết Google tại trang cá nhân.");

        await using var transaction = await db.Database.BeginTransactionAsync(IsolationLevel.Serializable, cancellationToken);
        if (await db.Users.AnyAsync(x => x.Email == identity.Email || x.GoogleSubject == identity.Subject, cancellationToken) ||
            await db.ExternalLogins.AnyAsync(x => x.Provider == "Google" && x.Subject == identity.Subject, cancellationToken))
            throw new OnboardingException(409, "Tài khoản Google hoặc email này vừa được đăng ký. Vui lòng đăng nhập lại.");
        var role = await db.Roles.SingleAsync(x => x.Code == "Shopper", cancellationToken);
        var user = new User
        {
            Email = identity.Email, Username = "g_" + Guid.NewGuid().ToString("N"),
            GoogleSubject = identity.Subject, IsEmailVerified = true,
            PasswordHash = BCrypt.Net.BCrypt.HashPassword(Convert.ToHexString(RandomNumberGenerator.GetBytes(32)))
        };
        db.Users.Add(user);
        await db.SaveChangesAsync(cancellationToken);
        db.UserProfiles.Add(new UserProfile { UserId = user.Id, DisplayName = identity.Name[..Math.Min(identity.Name.Length, 150)], AvatarUrl = identity.Picture });
        db.UserRoles.Add(new UserRole { UserId = user.Id, RoleId = role.Id });
        db.ExternalLogins.Add(new ExternalLogin { UserId = user.Id, Provider = "Google", Subject = identity.Subject });
        await db.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return await auth.CreateSessionAsync(user.PublicId, session, cancellationToken);
    }

    public async Task LinkGoogleAsync(Guid userId, GoogleSignInRequest request, CancellationToken cancellationToken)
    {
        var identity = await google.VerifyAsync(request.Credential, cancellationToken);
        await using var transaction = await db.Database.BeginTransactionAsync(IsolationLevel.Serializable, cancellationToken);
        var user = await db.Users.SingleOrDefaultAsync(x => x.PublicId == userId, cancellationToken)
            ?? throw new OnboardingException(404, "Không tìm thấy tài khoản.");
        if (!string.Equals(user.Status, "active", StringComparison.OrdinalIgnoreCase))
            throw new OnboardingException(403, "Tài khoản hiện không được phép liên kết Google.");
        if (!string.Equals(user.Email, identity.Email, StringComparison.OrdinalIgnoreCase))
            throw new OnboardingException(400, "Hãy chọn tài khoản Google có cùng email với tài khoản FashionAI.");
        if ((!string.IsNullOrEmpty(user.GoogleSubject) && user.GoogleSubject != identity.Subject) ||
            await db.Users.AnyAsync(x => x.Id != user.Id && x.GoogleSubject == identity.Subject, cancellationToken))
            throw new OnboardingException(409, "Tài khoản Google đã liên kết với một tài khoản khác.");
        var existing = await db.ExternalLogins.Where(x => x.Provider == "Google" && (x.UserId == user.Id || x.Subject == identity.Subject))
            .ToListAsync(cancellationToken);
        if (existing.Any(x => x.UserId != user.Id || x.Subject != identity.Subject))
            throw new OnboardingException(409, "Tài khoản Google đã liên kết với một tài khoản khác.");
        if (existing.Count == 0) db.ExternalLogins.Add(new ExternalLogin { UserId = user.Id, Provider = "Google", Subject = identity.Subject });
        user.GoogleSubject = identity.Subject;
        user.IsEmailVerified = true;
        try
        {
            await db.SaveChangesAsync(cancellationToken);
            await transaction.CommitAsync(cancellationToken);
        }
        catch (DbUpdateException error) when (error.InnerException is Microsoft.Data.SqlClient.SqlException { Number: 2601 or 2627 })
        {
            throw new OnboardingException(409, "Tài khoản Google đã liên kết với một tài khoản khác.");
        }
    }

    public async Task<MerchantEnrollmentStatusDto> GetMerchantStatusAsync(Guid userId, CancellationToken cancellationToken)
    {
        var merchant = await db.Merchants.AsNoTracking().Where(x => x.OwnerUser.PublicId == userId)
            .OrderBy(x => x.Id).Select(x => new { x.Id, x.ShopName }).FirstOrDefaultAsync(cancellationToken);
        if (merchant is null) return new(false, null, null, null);
        var agreement = await db.MerchantAgreements.AsNoTracking().Where(x => x.MerchantId == merchant.Id)
            .OrderByDescending(x => x.AcceptedAt).FirstOrDefaultAsync(cancellationToken);
        return new(true, merchant.ShopName, agreement?.Version, agreement?.AcceptedAt);
    }

    public async Task<LoginResult> EnrollMerchantAsync(Guid userId, MerchantEnrollmentRequest request, LoginSessionContext session, CancellationToken cancellationToken)
    {
        if (!request.AcceptContract) throw new OnboardingException(400, "Bạn cần đọc và chấp thuận hợp đồng nhà bán hàng.");
        if (request.ContractVersion != ContractVersion) throw new OnboardingException(409, "Hợp đồng đã thay đổi. Hãy tải lại và đọc phiên bản mới.");
        if (request.ShopName.Trim().Length < 2 || request.LegalName.Trim().Length < 2)
            throw new OnboardingException(400, "Vui lòng điền tên cửa hàng và người đại diện hợp lệ.");
        await using var transaction = await db.Database.BeginTransactionAsync(IsolationLevel.Serializable, cancellationToken);
        var user = await db.Users.SingleAsync(x => x.PublicId == userId, cancellationToken);
        if (user.Status != "active") throw new OnboardingException(403, "Tài khoản không được phép đăng ký Studio.");
        var merchant = await db.Merchants.Where(x => x.OwnerUserId == user.Id).OrderBy(x => x.Id).FirstOrDefaultAsync(cancellationToken);
        if (merchant?.Status == "rejected") throw new OnboardingException(403, "Hồ sơ cửa hàng đang bị hạn chế. Vui lòng liên hệ hỗ trợ.");
        if (merchant is null)
        {
            merchant = new Merchant { OwnerUserId = user.Id, ShopName = request.ShopName.Trim(), Status = "pending" };
            db.Merchants.Add(merchant);
            await db.SaveChangesAsync(cancellationToken);
        }
        var accepted = await db.MerchantAgreements.AnyAsync(x => x.UserId == user.Id && x.Version == ContractVersion, cancellationToken);
        if (!accepted)
        {
            merchant.ShopName = request.ShopName.Trim();
            db.MerchantAgreements.Add(new MerchantAgreement
            {
                MerchantId = merchant.Id, UserId = user.Id, Version = ContractVersion,
                LegalName = request.LegalName.Trim(), ContactPhone = request.ContactPhone.Trim(),
                ContractText = ContractText, ContractSha256 = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(ContractText))),
                AcceptedAt = DateTime.UtcNow, AcceptedIp = session.IpAddress
            });
        }
        var roles = await db.Roles.Where(x => x.Code == "Shopper" || x.Code == "Merchant").ToListAsync(cancellationToken);
        if (roles.Count != 2) throw new OnboardingException(503, "Vai trò hệ thống chưa được cấu hình đầy đủ.");
        foreach (var role in roles)
            if (!await db.UserRoles.AnyAsync(x => x.UserId == user.Id && x.RoleId == role.Id, cancellationToken))
                db.UserRoles.Add(new UserRole { UserId = user.Id, RoleId = role.Id });
        await db.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return await auth.CreateSessionAsync(user.PublicId, session, cancellationToken);
    }
}
