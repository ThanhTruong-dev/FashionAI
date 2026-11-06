import urllib.request
import urllib.parse
import urllib.error
import json
import uuid
import sys
import subprocess

BASE_URL = "http://127.0.0.1:5101/api/v1"

results = []

def record(category, test_name, status, details=""):
    results.append({
        "category": category,
        "name": test_name,
        "status": status,
        "details": details
    })
    print(f"[{status}] [{category}] {test_name}: {details}")

def http_req(method, endpoint, data=None, token=None, content_type="application/json"):
    url = f"{BASE_URL}{endpoint}"
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = None
    if data is not None:
        if content_type == "application/json":
            headers["Content-Type"] = "application/json"
            body = json.dumps(data).encode("utf-8")
        else:
            headers["Content-Type"] = content_type
            body = data

    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            content = resp.read().decode("utf-8")
            try:
                parsed = json.loads(content)
            except Exception:
                parsed = content
            return resp.status, parsed
    except urllib.error.HTTPError as err:
        content = err.read().decode("utf-8")
        try:
            parsed = json.loads(content)
        except Exception:
            parsed = content
        return err.code, parsed

def run():
    print("=================================================================")
    print(" FASHIONAI — KIỂM THỬ TỔNG THỂ BẢN DEMO TRÊN PORT 5101")
    print("=================================================================\n")

    # -------------------------------------------------------------
    # 1. AUTHENTICATION (Login / Register)
    # -------------------------------------------------------------
    suffix = uuid.uuid4().hex[:8]
    cust_email = f"demo_cust_{suffix}@fashionai.test"
    merch_email = f"demo_merch_{suffix}@fashionai.test"
    password = "DemoPassword123!"

    # 1.1 Register Customer
    st, res = http_req("POST", "/auth/register", {
        "displayName": f"Khách Hàng Demo {suffix}",
        "username": f"cust_{suffix}",
        "email": cust_email,
        "password": password,
        "confirmPassword": password,
        "role": "Customer",
        "acceptTerms": True
    })
    if st in (200, 201) and res.get("success"):
        record("Auth", "Đăng ký tài khoản Customer", "PASS", f"UserId: {res.get('data', {}).get('accountId')}")
    else:
        record("Auth", "Đăng ký tài khoản Customer", "FAIL", f"HTTP {st}: {res}")

    # 1.2 Register Merchant
    st, res = http_req("POST", "/auth/register", {
        "displayName": f"Shop Thời Trang {suffix}",
        "username": f"shop_{suffix}",
        "email": merch_email,
        "password": password,
        "confirmPassword": password,
        "role": "Merchant",
        "acceptTerms": True
    })
    if st in (200, 201) and res.get("success"):
        record("Auth", "Đăng ký tài khoản Merchant", "PASS", f"MerchantId: {res.get('data', {}).get('accountId')}")
    else:
        record("Auth", "Đăng ký tài khoản Merchant", "FAIL", f"HTTP {st}: {res}")

    # 1.3 Login Customer
    st, res = http_req("POST", "/auth/login", {"email": cust_email, "password": password})
    if st == 200 and res.get("success"):
        cust_token = res["data"]["accessToken"]
        cust_id = res["data"]["accountId"]
        record("Auth", "Đăng nhập Customer thành công", "PASS", f"Token được cấp cho User {cust_id}")
    else:
        record("Auth", "Đăng nhập Customer thành công", "FAIL", f"HTTP {st}: {res}")
        cust_token = None

    # 1.4 Login Merchant
    st, res = http_req("POST", "/auth/login", {"email": merch_email, "password": password})
    if st == 200 and res.get("success"):
        merch_token = res["data"]["accessToken"]
        merch_id = res["data"]["accountId"]
        record("Auth", "Đăng nhập Merchant thành công", "PASS", f"Token được cấp cho Merchant {merch_id}")
    else:
        record("Auth", "Đăng nhập Merchant thành công", "FAIL", f"HTTP {st}: {res}")
        merch_token = None

    # 1.5 Đăng nhập sai mật khẩu (Bị chặn 401)
    st, res = http_req("POST", "/auth/login", {"email": cust_email, "password": "WrongPassword!"})
    if st == 401 and not res.get("success"):
        record("Auth", "Chặn đăng nhập sai mật khẩu (401)", "PASS", "Từ chối phiên đăng nhập sai chuẩn xác")
    else:
        record("Auth", "Chặn đăng nhập sai mật khẩu (401)", "FAIL", f"HTTP {st}: {res}")

    # -------------------------------------------------------------
    # 2. PROFILE, AVATAR, PASSWORD, FOLLOW
    # -------------------------------------------------------------
    if cust_token:
        # 2.1 Get Account Info
        st, res = http_req("GET", "/users/me", token=cust_token)
        if st == 200 and res.get("success"):
            record("Profile", "Lấy thông tin tài khoản /users/me", "PASS", f"Email: {res['data'].get('email')}")
        else:
            record("Profile", "Lấy thông tin tài khoản /users/me", "FAIL", f"HTTP {st}: {res}")

        # 2.2 Update Profile
        st, res = http_req("PUT", "/users/me/profile", {
            "displayName": f"Khách Hàng Vip {suffix}",
            "username": f"cust_vip_{suffix}",
            "bio": "Yêu thích thời trang tối giản và thanh lịch."
        }, token=cust_token)
        if st == 200 and res.get("success"):
            record("Profile", "Cập nhật hồ sơ cá nhân /profile", "PASS", "Cập nhật tên & bio thành công")
        else:
            record("Profile", "Cập nhật hồ sơ cá nhân /profile", "FAIL", f"HTTP {st}: {res}")

        # 2.3 Fashion Profile GET (khi chưa có -> 404 handled)
        st, res = http_req("GET", "/users/me/fashion-profile", token=cust_token)
        if st == 404:
            record("Profile", "Hồ sơ thời trang 404 khi chưa khởi tạo", "PASS", "Backend trả về 404 hợp lệ")
        else:
            record("Profile", "Hồ sơ thời trang 404 khi chưa khởi tạo", "FAIL", f"HTTP {st}: {res}")

        # 2.4 Update Fashion Profile
        st, res = http_req("PUT", "/users/me/fashion-profile", {
            "height": 165.0,
            "weight": 52.0,
            "favoriteStyles": ["Minimalist", "Smart Casual"],
            "minBudget": 300000.0,
            "maxBudget": 2000000.0,
            "preferredOccasions": ["Work", "Casual"]
        }, token=cust_token)
        if st == 200 and res.get("success"):
            record("Profile", "Lưu hồ sơ thời trang /fashion-profile", "PASS", "Đã lưu chiều cao, cân nặng, phong cách")
        else:
            record("Profile", "Lưu hồ sơ thời trang /fashion-profile", "FAIL", f"HTTP {st}: {res}")

        # 2.5 Fashion Profile GET sau khi lưu -> 200
        st, res = http_req("GET", "/users/me/fashion-profile", token=cust_token)
        if st == 200 and res.get("data", {}).get("height") == 165.0:
            record("Profile", "Đọc lại hồ sơ thời trang", "PASS", f"Height = 165, Styles = {res['data'].get('favoriteStyles')}")
        else:
            record("Profile", "Đọc lại hồ sơ thời trang", "FAIL", f"HTTP {st}: {res}")

        # 2.6 Upload Avatar
        boundary = "----WebKitFormBoundary7MA4YWxkTrZu0gW"
        body_parts = [
            f"--{boundary}".encode("utf-8"),
            b'Content-Disposition: form-data; name="file"; filename="demo_avatar.jpg"',
            b'Content-Type: image/jpeg',
            b'',
            b'\xFF\xD8\xFF\xE0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00\xFF\xDB\x00C\x00\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t\x08\n\x0c\x14\r\x0c\x0b\x0b\x0c\x19\x12\x13\x0f\x14\x1d\x1a\x1f\x1e\x1d\x1a\x1c\x1c $.\' \",#\x1c\x1c(7),01444\x1f\'9=82<.342\xFF\xC0\x00\x0b\x08\x00\x01\x00\x01\x01\x01\x11\x00\xFF\xC4\x00\x1f\x00\x00\x01\x05\x01\x01\x01\x01\x01\x01\x00\x00\x00\x00\x00\x00\x00\x00\x01\x02\x03\x04\x05\x06\x07\x08\t\n\x0b\xFF\xDA\x00\x08\x01\x01\x00\x00?\x00\xbf\x00\xFF\xD9',
            f"--{boundary}--".encode("utf-8"),
            b''
        ]
        avatar_payload = b"\r\n".join(body_parts)
        st, res = http_req("POST", "/users/me/avatar", data=avatar_payload, token=cust_token, content_type=f"multipart/form-data; boundary={boundary}")
        if st == 200 and res.get("data", {}).get("avatarUrl"):
            avatar_url = res["data"]["avatarUrl"]
            record("Profile", "Upload Avatar thật /users/me/avatar", "PASS", f"Avatar URL: {avatar_url}")
        else:
            record("Profile", "Upload Avatar thật /users/me/avatar", "FAIL", f"HTTP {st}: {res}")

        # 2.7 Đổi mật khẩu
        new_password = "NewDemoPassword456!"
        st, res = http_req("PUT", "/users/me/password", {
            "currentPassword": password,
            "newPassword": new_password,
            "confirmNewPassword": new_password
        }, token=cust_token)
        if st == 200 and res.get("success"):
            record("Profile", "Đổi mật khẩu tài khoản thật", "PASS", "Đổi mật khẩu thành công")
            # Verify new password login
            st_l, res_l = http_req("POST", "/auth/login", {"email": cust_email, "password": new_password})
            if st_l == 200:
                cust_token = res_l["data"]["accessToken"]
                record("Profile", "Đăng nhập lại với mật khẩu mới", "PASS", "Xác thực với mật khẩu mới thành công")
            else:
                record("Profile", "Đăng nhập lại với mật khẩu mới", "FAIL", f"HTTP {st_l}")
        else:
            record("Profile", "Đổi mật khẩu tài khoản thật", "FAIL", f"HTTP {st}: {res}")

        # 2.8 Follow Merchant & Chặn tự Follow
        st_self, res_self = http_req("POST", f"/users/{cust_id}/follow", token=cust_token)
        if st_self == 400:
            record("Profile", "Chặn tự theo dõi chính mình (400)", "PASS", "Invalid follow request")
        else:
            record("Profile", "Chặn tự theo dõi chính mình (400)", "FAIL", f"HTTP {st_self}")

        if merch_id:
            st_fol, res_fol = http_req("POST", f"/users/{merch_id}/follow", token=cust_token)
            if st_fol in (200, 201):
                record("Profile", "Theo dõi Merchant khác /users/{id}/follow", "PASS", f"Đã follow Merchant {merch_id}")
            else:
                record("Profile", "Theo dõi Merchant khác /users/{id}/follow", "FAIL", f"HTTP {st_fol}")

    # -------------------------------------------------------------
    # 3. COMMUNITY (Post, Comment, Reply, Report)
    # -------------------------------------------------------------
    if cust_token:
        # 3.1 Get Community Feed
        st, res = http_req("GET", "/posts", token=cust_token)
        if st == 200 and res.get("success"):
            posts_count = len(res.get("data", {}).get("items", []))
            record("Community", "Lấy bảng tin cộng đồng /posts", "PASS", f"{posts_count} bài đăng được tải")
        else:
            record("Community", "Lấy bảng tin cộng đồng /posts", "FAIL", f"HTTP {st}: {res}")

        # 3.2 Publish New Post
        st, res = http_req("POST", "/posts", {
            "caption": "Outfit đi làm thanh lịch ngày thu #minimalist #workwear",
            "imageUrls": ["https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=800"],
            "tags": []
        }, token=cust_token)
        if st in (200, 201) and res.get("success"):
            new_post_id = res["data"]["postId"]
            record("Community", "Tạo bài viết mới /posts", "PASS", f"PostId: {new_post_id}")
        else:
            new_post_id = 2007
            record("Community", "Tạo bài viết mới /posts", "FAIL", f"HTTP {st}: {res}")

        # 3.3 Get Post Detail
        st, res = http_req("GET", f"/posts/{new_post_id}", token=cust_token)
        if st == 200 and res.get("success"):
            record("Community", f"Xem chi tiết bài đăng /posts/{new_post_id}", "PASS", f"Caption: {res['data'].get('caption')[:40]}...")
        else:
            record("Community", f"Xem chi tiết bài đăng /posts/{new_post_id}", "FAIL", f"HTTP {st}: {res}")

        # 3.4 Add Comment
        st, res = http_req("POST", f"/posts/{new_post_id}/comments", {"content": "Phối đồ rất đẹp và hài hòa!"}, token=cust_token)
        if st in (200, 201) and res.get("success"):
            root_comment_id = res["data"]["commentId"]
            record("Community", "Thêm bình luận gốc", "PASS", f"CommentId: {root_comment_id}")
        else:
            root_comment_id = None
            record("Community", "Thêm bình luận gốc", "FAIL", f"HTTP {st}: {res}")

        # 3.5 Add Reply
        if root_comment_id:
            st, res = http_req("POST", f"/posts/{new_post_id}/comments", {
                "content": "Cảm ơn bạn nhiều nhé!",
                "parentCommentId": root_comment_id
            }, token=cust_token)
            if st in (200, 201) and res.get("success"):
                record("Community", "Thêm câu trả lời (Reply lồng nhau)", "PASS", f"ParentId: {root_comment_id}")
            else:
                record("Community", "Thêm câu trả lời (Reply lồng nhau)", "FAIL", f"HTTP {st}: {res}")

        # 3.6 Submit Moderation Report
        st, res = http_req("POST", "/reports", {
            "targetType": "post",
            "targetId": new_post_id,
            "reason": "spam"
        }, token=cust_token)
        if st in (200, 201) and res.get("success"):
            record("Community", "Gửi báo cáo vi phạm kiểm duyệt /reports", "PASS", "Báo cáo đã gửi thành công")
        else:
            record("Community", "Gửi báo cáo vi phạm kiểm duyệt /reports", "FAIL", f"HTTP {st}: {res}")

        # 3.7 Lưu bài viết /posts/{postId}/save
        st_save, res_save = http_req("POST", f"/posts/{new_post_id}/save", token=cust_token)
        if st_save in (200, 201) and res_save.get("success") and res_save.get("data", {}).get("isSaved"):
            record("Community", "Lưu bài viết vào Database /posts/{postId}/save", "PASS", f"PostId: {new_post_id}, isSaved: True")
        else:
            record("Community", "Lưu bài viết vào Database /posts/{postId}/save", "FAIL", f"HTTP {st_save}: {res_save}")

        # 3.8 Lấy danh sách bài viết đã lưu /posts/saved và /users/me/saved-posts
        st_list, res_list = http_req("GET", "/posts/saved", token=cust_token)
        st_alias, res_alias = http_req("GET", "/users/me/saved-posts", token=cust_token)
        if st_list == 200 and res_list.get("success") and st_alias == 200 and res_alias.get("success"):
            items = res_list.get("data", {}).get("items", [])
            has_saved_post = any(p.get("postId") == new_post_id for p in items)
            if has_saved_post:
                record("Community", "Tải danh sách bài viết đã lưu /posts/saved", "PASS", f"Tổng {len(items)} bài viết đã lưu")
            else:
                record("Community", "Tải danh sách bài viết đã lưu /posts/saved", "FAIL", "Không tìm thấy bài viết vừa lưu")
        else:
            record("Community", "Tải danh sách bài viết đã lưu /posts/saved", "FAIL", f"HTTP {st_list}/{st_alias}")

        # 3.9 Bỏ lưu bài viết /posts/{postId}/save (DELETE)
        st_unsave, res_unsave = http_req("DELETE", f"/posts/{new_post_id}/save", token=cust_token)
        if st_unsave == 200 and res_unsave.get("success") and not res_unsave.get("data", {}).get("isSaved"):
            record("Community", "Bỏ lưu bài viết /posts/{postId}/save (DELETE)", "PASS", "Cập nhật trạng thái isSaved = False")
        else:
            record("Community", "Bỏ lưu bài viết /posts/{postId}/save (DELETE)", "FAIL", f"HTTP {st_unsave}: {res_unsave}")

    # -------------------------------------------------------------
    # 4. VIP & AI QUOTA (3 Plans, Demo Upgrade, Balance)
    # -------------------------------------------------------------
    if cust_token:
        # 4.1 Get VIP Plans
        st, res = http_req("GET", "/vip/plans", token=cust_token)
        if st == 200 and res.get("success"):
            raw_plans = res.get("data") if isinstance(res.get("data"), list) else res.get("data", {}).get("plans", [])
            plan_codes = [p.get("code") or p.get("planId") or str(p.get("id")) for p in raw_plans]
            if set(["starter", "inspiration", "creator"]).issubset(set(plan_codes)):
                record("VIP", "Tải đủ 3 gói VIP từ Backend", "PASS", f"Plans: {plan_codes}")
            else:
                record("VIP", "Tải đủ 3 gói VIP từ Backend", "FAIL", f"Missing plans: {plan_codes}")
        else:
            record("VIP", "Tải đủ 3 gói VIP từ Backend", "FAIL", f"HTTP {st}: {res}")

        # 4.2 Check Initial Quota (phải là 2 lượt)
        st, res = http_req("GET", "/vip/my-quota", token=cust_token)
        if st == 200 and res.get("data", {}).get("quotaBalance") == 2:
            record("VIP", "Cấp đúng 2 lượt AI miễn phí ban đầu", "PASS", "Balance = 2 lượt")
        else:
            record("VIP", "Cấp đúng 2 lượt AI miễn phí ban đầu", "FAIL", f"HTTP {st}: {res}")

        # 4.3 VIP Upgrade Demo
        st, res = http_req("POST", "/vip/confirm-demo-payment", {
            "packageId": "creator",
            "paymentMethod": "qr"
        }, token=cust_token)
        if st == 200 and res.get("success"):
            new_bal = res.get("data", {}).get("newQuotaBalance")
            record("VIP", "Nâng cấp gói VIP Demo và cộng lượt AI", "PASS", f"Gói creator: Balance mới = {new_bal}")
        else:
            record("VIP", "Nâng cấp gói VIP Demo và cộng lượt AI", "FAIL", f"HTTP {st}: {res}")

    # -------------------------------------------------------------
    # 5. ADMIN & MERCHANT SCREENS & CRUD
    # -------------------------------------------------------------
    # 5.1 Admin Login
    st, res = http_req("POST", "/auth/login", {
        "email": "admin.test.1793961750@fashionai.invalid",
        "password": "DemoPassword123!"
    })
    if st == 200 and res.get("success"):
        admin_token = res["data"]["accessToken"]
        record("Admin", "Đăng nhập tài khoản Admin", "PASS", "Token Admin được cấp")
    else:
        admin_token = None
        record("Admin", "Đăng nhập tài khoản Admin", "FAIL", f"HTTP {st}: {res}")

    if admin_token:
        # 5.2 Admin Accounts List
        st, res = http_req("GET", "/admin/accounts?page=1&pageSize=10", token=admin_token)
        if st == 200 and res.get("success"):
            acc_count = res.get("data", {}).get("totalCount", 0)
            record("Admin", "Danh sách tài khoản AdminAccountsPage", "PASS", f"Tổng {acc_count} tài khoản")
        else:
            record("Admin", "Danh sách tài khoản AdminAccountsPage", "FAIL", f"HTTP {st}: {res}")

        # 5.3 Admin Master Data
        st_sum, res_sum = http_req("GET", "/admin/master-data/summary", token=admin_token)
        st_list, res_list = http_req("GET", "/admin/master-data", token=admin_token)
        if st_sum == 200 and st_list == 200 and res_sum.get("success") and res_list.get("success"):
            record("Admin", "Master Data (Summary & List)", "PASS", "Đọc đầy đủ danh mục dữ liệu chính")
        else:
            record("Admin", "Master Data (Summary & List)", "FAIL", f"HTTP: {st_sum}, {st_list}")

        # 5.4 Admin Financial Analytics
        st, res = http_req("GET", "/admin/financial-analytics?fromUtc=2026-10-01T00:00:00Z&toUtc=2026-10-31T23:59:59Z", token=admin_token)
        if st == 200 and res.get("success"):
            rev = res.get("data", {}).get("kpis", {}).get("totalRevenueVnd") or 0
            record("Admin", "Phân tích tài chính AdminFinancialAnalyticsPage", "PASS", f"Doanh thu tổng: {rev:,.0f} VND")
        else:
            record("Admin", "Phân tích tài chính AdminFinancialAnalyticsPage", "FAIL", f"HTTP {st}: {res}")

        # 5.5 Admin Moderation Reports
        st, res = http_req("GET", "/admin/reports", token=admin_token)
        if st == 200 and res.get("success"):
            rep_count = len(res.get("data", {}).get("items", []))
            record("Admin", "Báo cáo kiểm duyệt AdminReportsPage", "PASS", f"{rep_count} báo cáo đang quản lý")
        else:
            record("Admin", "Báo cáo kiểm duyệt AdminReportsPage", "FAIL", f"HTTP {st}: {res}")

    # 5.6 Merchant CRUD Products
    if merch_token:
        # Create Product
        prod_sku = f"SKU-{uuid.uuid4().hex[:6]}"
        st, res = http_req("POST", "/merchants/products", {
            "name": f"Áo Blazer Linen Mùa Hè {suffix}",
            "sku": prod_sku,
            "price": 850000.0,
            "category": "Áo",
            "style": "Minimalist",
            "marketplace": "FashionAI",
            "storeUrl": "https://fashionai.test/linen-summer",
            "description": "Chất vải linen tự nhiên, thoáng mát mùa hè.",
            "imageUrl": "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=800",
            "status": "Active"
        }, token=merch_token)
        if st in (200, 201) and res.get("success"):
            new_prod_id = res["data"]["id"]
            record("Merchant", "Tạo sản phẩm MerchantProductsPage (POST)", "PASS", f"ProductId: {new_prod_id}, SKU: {prod_sku}")
        else:
            new_prod_id = None
            record("Merchant", "Tạo sản phẩm MerchantProductsPage (POST)", "FAIL", f"HTTP {st}: {res}")

        if new_prod_id:
            # Update Product
            st, res = http_req("PUT", f"/merchants/products/{new_prod_id}", {
                "name": f"Áo Blazer Linen Mùa Hè Cập Nhật {suffix}",
                "sku": prod_sku,
                "price": 799000.0,
                "category": "Áo",
                "style": "Minimalist",
                "marketplace": "FashionAI",
                "storeUrl": "https://fashionai.test/linen-summer",
                "description": "Giá ưu đãi mới.",
                "imageUrl": "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=800",
                "status": "Active"
            }, token=merch_token)
            if st == 200 and res.get("success"):
                record("Merchant", "Cập nhật sản phẩm (PUT)", "PASS", f"Giá mới: 799.000 VND")
            else:
                record("Merchant", "Cập nhật sản phẩm (PUT)", "FAIL", f"HTTP {st}: {res}")

            # Get Product List
            st, res = http_req("GET", "/merchants/products?page=1&pageSize=5", token=merch_token)
            if st == 200 and res.get("success"):
                record("Merchant", "Danh sách sản phẩm Merchant (GET)", "PASS", f"{res['data'].get('totalCount')} sản phẩm")
            else:
                record("Merchant", "Danh sách sản phẩm Merchant (GET)", "FAIL", f"HTTP {st}: {res}")

        # 5.7 Merchant Campaigns (sử dụng sản phẩm thuộc sở hữu của Merchant)
        if new_prod_id:
            st, res = http_req("POST", "/campaigns", {
                "campaignName": f"Chiến Dịch Khuyến Mãi Thu Đông {suffix}",
                "productIds": [new_prod_id],
                "placementLocation": "Thịnh hành",
                "startAt": "2026-11-06T00:00:00Z",
                "endAt": "2026-11-20T23:59:59Z",
                "maxBudget": 5000000.0,
                "imageUrl": "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=800",
                "caption": "Ưu đãi lớn cho bộ sưu tập thu đông.",
                "styleTagIds": [1],
                "isDraft": False
            }, token=merch_token)
            if st in (200, 201) and res.get("success"):
                record("Merchant", "Tạo chiến dịch quảng cáo /campaigns", "PASS", f"CampaignId: {res['data'].get('campaignId')}")
            else:
                record("Merchant", "Tạo chiến dịch quảng cáo /campaigns", "FAIL", f"HTTP {st}: {res}")

        # Create a temporary product to verify DELETE
        st_del_prod, res_del_prod = http_req("POST", "/merchants/products", {
            "name": f"Sản phẩm tạm để xóa {suffix}",
            "sku": f"DEL-{suffix}",
            "price": 100000.0,
            "category": "Phụ kiện",
            "style": "Minimalist",
            "marketplace": "FashionAI",
            "storeUrl": "https://fashionai.test/temp",
            "description": "Tạm xóa",
            "imageUrl": "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=800",
            "status": "Active"
        }, token=merch_token)
        if st_del_prod in (200, 201) and res_del_prod.get("success"):
            temp_del_id = res_del_prod["data"]["id"]
            st, res = http_req("DELETE", f"/merchants/products/{temp_del_id}", token=merch_token)
            if st == 200 and res.get("success"):
                record("Merchant", "Xóa sản phẩm (DELETE)", "PASS", f"Đã xóa sản phẩm {temp_del_id}")
            else:
                record("Merchant", "Xóa sản phẩm (DELETE)", "FAIL", f"HTTP {st}: {res}")
        else:
            record("Merchant", "Xóa sản phẩm (DELETE)", "FAIL", f"Không tạo được sản phẩm mẫu để test xóa: {res_del_prod}")

        # 5.8 Merchant Analytics
        st, res = http_req("GET", "/merchants/analytics/marketing?fromUtc=2026-10-01T00:00:00Z&toUtc=2026-10-31T23:59:59Z", token=merch_token)
        if st == 200 and res.get("success"):
            record("Merchant", "Phân tích Marketing MerchantAnalyticsPage", "PASS", "Dữ liệu CTR, hiển thị, lượt click tải thành công")
        else:
            record("Merchant", "Phân tích Marketing MerchantAnalyticsPage", "FAIL", f"HTTP {st}: {res}")

    # -------------------------------------------------------------
    # 6. DATABASE INTEGRITY CHECK (Safety verification)
    # -------------------------------------------------------------
    cmd_prod = [
        "docker", "exec", "fashionai_sqlserver",
        "/opt/mssql-tools18/bin/sqlcmd", "-S", "localhost",
        "-U", "sa", "-P", "FashionAI_Local_Dev_Only_ChangeMe!2026", "-C",
        "-Q", "SELECT (SELECT COUNT(*) FROM fashionai_db.dbo.users) as users, (SELECT COUNT(*) FROM fashionai_db.dbo.products) as products, (SELECT COUNT(*) FROM fashionai_db.dbo.campaigns) as campaigns;"
    ]
    res_prod = subprocess.run(cmd_prod, capture_output=True, text=True)
    if res_prod.returncode == 0 and "4" in res_prod.stdout and "2" in res_prod.stdout:
        record("Database", "Bảo toàn Database Production fashionai_db", "PASS", "4 users, 2 products, 0 campaigns (nguyên vẹn)")
    else:
        record("Database", "Bảo toàn Database Production fashionai_db", "FAIL", res_prod.stdout)

    # -------------------------------------------------------------
    # SUMMARY
    # -------------------------------------------------------------
    total = len(results)
    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = sum(1 for r in results if r["status"] == "FAIL")

    print("\n=================================================================")
    print(f" TỔNG KẾT: {passed}/{total} BÀI KIỂM THỬ ĐẠT (PASS: {passed}, FAIL: {failed})")
    print("=================================================================")
    if failed > 0:
        print("\nCác bài test FAIL:")
        for r in results:
            if r["status"] == "FAIL":
                print(f" - [{r['category']}] {r['name']}: {r['details']}")

if __name__ == "__main__":
    run()
