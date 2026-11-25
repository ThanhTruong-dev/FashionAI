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
    private const string ContractVersion = "studio-2026-11-22-v2";
    private const string ContractText = """
        THỎA THUẬN HỢP TÁC NHÀ BÁN HÀNG FASHIONAI
        Phiên bản: studio-2026-11-22-v2 | Hiệu lực từ ngày 22/11/2026

        Văn bản này là thỏa thuận hợp tác điện tử giữa:
        - Bên A (Nền tảng): Hệ thống nền tảng công nghệ thời trang FashionAI.
        - Bên B (Nhà bán hàng): Cá nhân, hộ kinh doanh hoặc doanh nghiệp đăng ký sử dụng FashionAI Studio thông qua tài khoản FashionAI hợp lệ.

        ĐIỀU 1. PHẠM VI HỢP TÁC VÀ VAI TRÒ NỀN TẢNG
        1.1. FashionAI cung cấp không gian quản trị FashionAI Studio cho phép Bên B đăng tải danh mục sản phẩm thời trang, gắn liên kết mua hàng, gắn thẻ sản phẩm trên Cộng đồng, tham gia hệ thống gợi ý phối đồ AI Stylist (bao gồm thử đồ ảo 2D/3D), theo dõi chỉ số hiển thị/nhấp chuột (CTR), phân tích xu hướng và tạo chiến dịch quảng cáo.
        1.2. FashionAI hoạt động với vai trò nền tảng công nghệ gợi ý thời trang và kết nối mua sắm. FashionAI không trực tiếp bán hàng, không thu hộ tiền mua hàng và không phải là bên trong giao dịch mua bán giữa khách hàng với Bên B tại liên kết bên ngoài.

        ĐIỀU 2. TÀI KHOẢN, TƯ CÁCH ĐẠI DIỆN VÀ XÁC MINH CỬA HÀNG
        2.1. Bên B kích hoạt Studio trực tiếp trên tài khoản FashionAI hiện có và vẫn tiếp tục sử dụng đầy đủ các tính năng người dùng, Cộng đồng và AI Stylist.
        2.2. Người thực hiện đăng ký cam kết các thông tin đã cung cấp (tên cửa hàng, họ tên người đại diện, số điện thoại liên hệ) là trung thực, chính xác và có đầy đủ thẩm quyền đại diện hợp pháp cho cửa hàng/đơn vị kinh doanh.
        2.3. Việc hoàn tất đăng ký Studio không đồng nghĩa cửa hàng đã được FashionAI cấp chứng nhận xác minh. FashionAI có quyền yêu cầu bổ sung hồ sơ xác minh khi cần thiết để bảo vệ người tiêu dùng.

        ĐIỀU 3. TIÊU CHUẨN SẢN PHẨM, NỘI DUNG VÀ SỞ HỮU TRÍ TUỆ
        3.1. Bên B chịu hoàn toàn trách nhiệm về tính chính xác và kịp thời của thông tin sản phẩm, bao gồm: tên sản phẩm, giá niêm yết, tình trạng còn hàng, mô tả, hình ảnh và liên kết mua hàng (website riêng hoặc sàn thương mại điện tử).
        3.2. Bên B cam kết sản phẩm đăng tải là hàng hợp pháp, có nguồn gốc rõ ràng; nghiêm cấm đăng bán hàng giả, hàng nhái, hàng cấm lưu hành, hàng xâm phạm quyền sở hữu trí tuệ hoặc sử dụng nội dung sai sự thật, gây hiểu nhầm.
        3.3. Bên B bảo đảm có quyền sở hữu hoặc quyền sử dụng hợp pháp đối với hình ảnh, nhãn hiệu, mô tả tải lên; đồng thời cấp cho FashionAI quyền không độc quyền để lưu trữ, hiển thị và xử lý kỹ thuật (tối ưu ảnh, phân tích đặc trưng AI, mô phỏng thử đồ ảo) nhằm phục vụ việc gợi ý và quảng bá sản phẩm của chính Bên B trên nền tảng.

        ĐIỀU 4. TRÁCH NHIỆM VỚI KHÁCH HÀNG VÀ GIAO DỊCH MUA BÁN
        4.1. Toàn bộ quá trình đặt hàng, thanh toán tiền hàng, giao nhận, đổi trả, bảo hành và xuất hóa đơn sau khi khách hàng truy cập liên kết mua hàng của Bên B do Bên B trực tiếp thực hiện và chịu trách nhiệm theo pháp luật về bảo vệ quyền lợi người tiêu dùng.
        4.2. Bên B có trách nhiệm phối hợp giải quyết các khiếu nại từ khách hàng hoặc phản hồi cảnh báo chất lượng sản phẩm được ghi nhận từ hệ thống FashionAI.

        ĐIỀU 5. CHIẾN DỊCH QUẢNG CÁO, CHI PHÍ VÀ THANH TOÁN
        5.1. Việc ký kết Thỏa thuận này và sử dụng tính năng quản lý danh mục cơ bản trên Studio là hoàn toàn miễn phí, không tự động khởi tạo chiến dịch hay phát sinh chi phí thanh toán.
        5.2. Khi Bên B chủ động tạo Chiến dịch quảng cáo (đẩy ưu tiên hiển thị trên nền tảng), ngân sách, gói hiển thị, thời gian chạy và tổng số tiền cần thanh toán được công khai rõ ràng trước khi xác nhận thanh toán qua chuyển khoản ngân hàng/hệ thống đối soát SePay.
        5.3. Chiến dịch chỉ có hiệu lực và bắt đầu phân phối hiển thị sau khi hệ thống xác nhận thanh toán thành công. Trường hợp phát sinh lỗi giao dịch hoặc cần đối soát, Bên B gửi yêu cầu kèm mã giao dịch tại mục "Phản hồi nhà bán hàng" để được hỗ trợ kiểm tra.
        5.4. Chi phí tương ứng với phần chiến dịch đã được phân phối đúng cam kết không thuộc diện hoàn lại, trừ trường hợp sự cố kỹ thuật phát sinh hoàn toàn từ phía hệ thống FashionAI.

        ĐIỀU 6. DỮ LIỆU, THỐNG KÊ VÀ BẢO MẬT
        6.1. Bên B có trách nhiệm bảo mật thông tin đăng nhập, mật khẩu, mã xác thực và chịu trách nhiệm đối với mọi hoạt động phát sinh từ tài khoản của mình.
        6.2. Các số liệu thống kê (lượt xem, lượt nhấp CTR, xu hướng AI) được cung cấp ở dạng tổng hợp, ẩn danh nhằm bảo vệ dữ liệu cá nhân của người dùng cuối. Bên B không được sử dụng công cụ thu thập trái phép hoặc khai thác dữ liệu ngoài phạm vi Studio.
        6.3. FashionAI lưu giữ thông tin đăng ký, toàn văn phiên bản thỏa thuận, mã kiểm chứng toàn vẹn (SHA-256), thời điểm và địa chỉ IP xác nhận làm bằng chứng điện tử hợp pháp phục vụ vận hành và đối soát.

        ĐIỀU 7. KIỂM DUYỆT, XỬ LÝ VI PHẠM VÀ GIẢI QUYẾT KHIẾU NẠI
        7.1. FashionAI có quyền tạm ẩn sản phẩm, tạm dừng chiến dịch quảng cáo hoặc hạn chế/khóa quyền Studio nếu phát hiện nội dung vi phạm pháp luật, gian lận thông tin, vi phạm bản quyền hoặc có nhiều phản ánh tiêu cực xác thực gây ảnh hưởng tới người dùng.
        7.2. Mọi biện pháp hạn chế đều kèm thông báo lý do. Bên B có quyền gửi giải trình và yêu cầu xem xét lại qua kênh "Phản hồi nhà bán hàng" trong Studio và theo dõi trực tiếp trạng thái xử lý (Chưa đọc / Đang xử lý / Đã xử lý).

        ĐIỀU 8. SỬA ĐỔI, CHẤM DỨT HỢP TÁC VÀ LUẬT ÁP DỤNG
        8.1. Bên B có quyền ngừng sử dụng Studio hoặc ẩn/gỡ sản phẩm bất kỳ lúc nào sau khi hoàn tất các nghĩa vụ đang phát sinh (nếu có).
        8.2. FashionAI có thể cập nhật Thỏa thuận sang phiên bản mới để phù hợp với quy định pháp luật và chính sách vận hành; phiên bản mới sẽ được công bố minh bạch trên hệ thống.
        8.3. Thỏa thuận này được điều chỉnh theo pháp luật nước Cộng hòa Xã hội Chủ nghĩa Việt Nam. Mọi tranh chấp ưu tiên giải quyết thông qua thương lượng, hòa giải trên tinh thần thiện chí; trường hợp không đạt được thỏa thuận sẽ giải quyết tại cơ quan có thẩm quyền tại Việt Nam.

        ĐIỀU 9. HIỆU LỰC VÀ XÁC NHẬN GIAO KẾT ĐIỆN TỬ
        Khi Bên B tích chọn ô "Tôi đã đọc và đồng ý" và gửi biểu mẫu đăng ký Studio, Bên B xác nhận đã đọc, hiểu rõ và đồng ý bị ràng buộc bởi toàn bộ nội dung Thỏa thuận này. Xác nhận điện tử có giá trị pháp lý theo quy định của Luật Giao dịch điện tử và được lưu trữ trong hồ sơ để tra cứu lại.
        """;

    public MerchantContractDto GetContract() => new(ContractVersion, "Thỏa thuận hợp tác Nhà bán hàng FashionAI", ContractText);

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
            .OrderBy(x => x.Id).Select(x => new { x.Id, x.ShopName, x.Status }).FirstOrDefaultAsync(cancellationToken);
        if (merchant is null) return new(false, null, null, null, null);
        var agreement = await db.MerchantAgreements.AsNoTracking().Where(x => x.MerchantId == merchant.Id)
            .OrderByDescending(x => x.AcceptedAt).FirstOrDefaultAsync(cancellationToken);
        return new(true, merchant.ShopName, agreement?.Version, agreement?.AcceptedAt, merchant.Status);
    }

    public async Task<LoginResult> EnrollMerchantAsync(Guid userId, MerchantEnrollmentRequest request, LoginSessionContext session, CancellationToken cancellationToken)
    {
        if (!request.AcceptContract) throw new OnboardingException(400, "Bạn cần đọc và chấp thuận thỏa thuận nhà bán hàng.");
        if (request.ContractVersion != ContractVersion) throw new OnboardingException(409, "Thỏa thuận đã thay đổi. Hãy tải lại và đọc phiên bản mới.");
        if (request.LegalName.Trim().Length < 2)
            throw new OnboardingException(400, "Vui lòng điền họ tên người đại diện hợp lệ.");
        await using var transaction = await db.Database.BeginTransactionAsync(IsolationLevel.Serializable, cancellationToken);
        var user = await db.Users.SingleAsync(x => x.PublicId == userId, cancellationToken);
        if (user.Status != "active") throw new OnboardingException(403, "Tài khoản không được phép đăng ký Studio.");
        var profileDisplayName = await db.UserProfiles.AsNoTracking()
            .Where(x => x.UserId == user.Id)
            .Select(x => x.DisplayName)
            .FirstOrDefaultAsync(cancellationToken);
        var resolvedShopName = !string.IsNullOrWhiteSpace(profileDisplayName)
            ? profileDisplayName.Trim()
            : (!string.IsNullOrWhiteSpace(request.ShopName) ? request.ShopName.Trim() : user.Username);
        if (resolvedShopName.Length < 2)
            throw new OnboardingException(400, "Tên tài khoản cần có ít nhất 2 ký tự trước khi đăng ký nhà bán hàng.");
        var merchant = await db.Merchants.Where(x => x.OwnerUserId == user.Id).OrderBy(x => x.Id).FirstOrDefaultAsync(cancellationToken);
        if (merchant?.Status == "rejected") throw new OnboardingException(403, "Hồ sơ cửa hàng đang bị hạn chế. Vui lòng liên hệ hỗ trợ.");
        if (merchant is null)
        {
            merchant = new Merchant { OwnerUserId = user.Id, ShopName = resolvedShopName, Status = "pending" };
            db.Merchants.Add(merchant);
            await db.SaveChangesAsync(cancellationToken);
        }
        var accepted = await db.MerchantAgreements.AnyAsync(x => x.UserId == user.Id && x.Version == ContractVersion, cancellationToken);
        if (!accepted)
        {
            merchant.ShopName = resolvedShopName;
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
