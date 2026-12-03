import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Search, ShieldCheck, Trash2, UserPlus, X } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth";
import AdminCard from "../../components/admin/AdminCard";
import StatCard from "../../components/admin/StatCard";
import AccountTable from "../../components/admin/accounts/AccountTable";
import { LockAccountPanel, UnlockAccountPanel } from "../../components/admin/accounts/AccountActionPanels";
import MerchantVerificationPanel from "../../components/admin/accounts/MerchantVerificationPanel";
import { errorMessage } from "../../services/apiErrors";
import { formatNumber } from "../../utils/formatPrice";
import {
  changeAdminAccountStatus,
  createAdminAccount,
  deleteAdminAccount,
  getAdminAccountDetails,
  getAdminAccounts,
  reviewMerchantVerification,
} from "../../services/adminAccountsService";

const verificationLabels = { pending: "Chờ xét duyệt", verified: "Đã xác minh", active: "Đã xác minh", needs_more_info: "Cần bổ sung", rejected: "Bị từ chối" };
const reviewFilters = { "Chờ xác minh": "pending", "Cần bổ sung": "needs_more_info", "Bị từ chối": "rejected" };

const mapAccount = (item) => ({
  id: String(item.userId), userId: item.userId, merchantId: item.merchantId,
  name: item.displayName, email: item.email,
  role: item.roles?.includes("SuperAdmin")
    ? "SuperAdmin"
    : item.roles?.includes("Admin")
      ? "Admin"
      : item.roles?.includes("Merchant")
        ? "Merchant"
        : "Shopper",
  status: (item.merchantStatus === "pending" || item.merchantStatus === "needs_more_info")
    ? "Chờ xác minh"
    : item.userStatus === "locked"
      ? "Đang khóa"
      : "Hoạt động",
  verification: verificationLabels[item.merchantStatus] || "—",
  businessName: item.shopName || "—",
  registrationId: "—",
  storeUrl: "",
  submittedAt: item.createdAt || null,
});

function CreateAdminModal({ onClose, onCreated }) {
  const [form, setForm] = useState({ displayName: "", username: "", email: "", password: "" });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (form.displayName.trim().length < 2) {
      setError("Tên hiển thị phải có ít nhất 2 ký tự.");
      return;
    }
    if (!/^[a-zA-Z0-9._-]{3,50}$/.test(form.username.trim())) {
      setError("Tên đăng nhập phải dài 3–50 ký tự (chữ cái, số, ., _, -).");
      return;
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) {
      setError("Email không đúng định dạng.");
      return;
    }
    if (!/^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{8,}$/.test(form.password)) {
      setError("Mật khẩu phải từ 8 ký tự trở lên, gồm chữ hoa, chữ thường và số.");
      return;
    }

    setSubmitting(true);
    try {
      const created = await createAdminAccount({
        displayName: form.displayName.trim(),
        username: form.username.trim(),
        email: form.email.trim(),
        password: form.password,
      });
      onCreated(created);
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/50 p-4 backdrop-blur-xs" role="dialog" aria-modal="true" aria-labelledby="create-admin-title">
      <div className="w-full max-w-md rounded-xl border border-line bg-white p-5 shadow-2xl">
        <div className="flex items-start justify-between gap-3 border-b border-divider pb-3">
          <div>
            <p className="flex items-center gap-1 text-[9px] font-bold tracking-wide text-primary">
              <ShieldCheck size={12} aria-hidden="true" /> QUYỀN SUPER ADMIN
            </p>
            <h2 id="create-admin-title" className="mt-0.5 font-serif text-lg font-bold text-ink">
              Thêm tài khoản Admin mới
            </h2>
          </div>
          <button type="button" onClick={onClose} aria-label="Đóng hộp thoại" className="rounded-md p-1.5 text-muted hover:bg-neutral-soft hover:text-ink">
            <X size={16} />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-3">
          {error && <p role="alert" className="rounded-md bg-danger/10 px-3 py-2 text-[11px] text-danger">{error}</p>}
          <div>
            <label htmlFor="new-admin-name" className="mb-1 block text-[10px] font-semibold text-ink">Tên hiển thị</label>
            <input
              id="new-admin-name"
              type="text"
              value={form.displayName}
              onChange={(e) => setForm((c) => ({ ...c, displayName: e.target.value }))}
              placeholder="VD: Quản trị viên Nội dung"
              disabled={submitting}
              className="w-full rounded-md border border-line bg-white px-3 py-2 text-xs outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft"
            />
          </div>
          <div>
            <label htmlFor="new-admin-username" className="mb-1 block text-[10px] font-semibold text-ink">Tên đăng nhập</label>
            <input
              id="new-admin-username"
              type="text"
              value={form.username}
              onChange={(e) => setForm((c) => ({ ...c, username: e.target.value }))}
              placeholder="VD: admin.content"
              disabled={submitting}
              className="w-full rounded-md border border-line bg-white px-3 py-2 text-xs outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft"
            />
          </div>
          <div>
            <label htmlFor="new-admin-email" className="mb-1 block text-[10px] font-semibold text-ink">Email đăng nhập</label>
            <input
              id="new-admin-email"
              type="email"
              value={form.email}
              onChange={(e) => setForm((c) => ({ ...c, email: e.target.value }))}
              placeholder="VD: admin2@fashionai.example"
              disabled={submitting}
              className="w-full rounded-md border border-line bg-white px-3 py-2 text-xs outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft"
            />
          </div>
          <div>
            <label htmlFor="new-admin-password" className="mb-1 block text-[10px] font-semibold text-ink">Mật khẩu khởi tạo</label>
            <input
              id="new-admin-password"
              type="password"
              value={form.password}
              onChange={(e) => setForm((c) => ({ ...c, password: e.target.value }))}
              placeholder="Ít nhất 8 ký tự (chữ hoa, thường, số)"
              disabled={submitting}
              className="w-full rounded-md border border-line bg-white px-3 py-2 text-xs outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft"
            />
          </div>
          <p className="text-[10px] leading-4 text-muted">
            Tài khoản tạo mới sẽ có vai trò <strong>Admin</strong> (không có quyền thêm/xóa Admin khác và không thể xóa hoặc khóa Super Admin).
          </p>
          <div className="flex justify-end gap-2 border-t border-divider pt-3">
            <button type="button" onClick={onClose} disabled={submitting} className="rounded-md border border-line bg-white px-3.5 py-2 text-xs font-semibold text-ink hover:bg-neutral-soft disabled:opacity-50">
              Hủy
            </button>
            <button type="submit" disabled={submitting} className="inline-flex items-center gap-1.5 rounded-md bg-primary px-4 py-2 text-xs font-semibold text-white hover:bg-[#501020] disabled:opacity-50">
              <UserPlus size={14} aria-hidden="true" />
              {submitting ? "Đang tạo…" : "Tạo tài khoản Admin"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

function DeleteAdminModal({ account, onClose, onConfirm, busy }) {
  if (!account) return null;
  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/50 p-4 backdrop-blur-xs" role="dialog" aria-modal="true" aria-labelledby="delete-admin-title">
      <div className="w-full max-w-md rounded-xl border border-line bg-white p-5 shadow-2xl">
        <div className="flex items-start justify-between gap-3 border-b border-divider pb-3">
          <div>
            <p className="text-[9px] font-bold tracking-wide text-danger">XÁC NHẬN XÓA ADMIN</p>
            <h2 id="delete-admin-title" className="mt-0.5 font-serif text-lg font-bold text-ink">
              Xóa tài khoản {account.name}?
            </h2>
          </div>
          <button type="button" onClick={onClose} aria-label="Đóng hộp thoại" className="rounded-md p-1.5 text-muted hover:bg-neutral-soft hover:text-ink">
            <X size={16} />
          </button>
        </div>
        <p className="mt-3 text-xs leading-5 text-muted">
          Tài khoản Admin <strong className="text-ink">{account.email}</strong> sẽ bị thu hồi toàn bộ quyền quản trị, đăng xuất khỏi mọi thiết bị và xóa khỏi danh sách quản trị. Thao tác này không thể hoàn tác.
        </p>
        <div className="mt-5 flex justify-end gap-2 border-t border-divider pt-3">
          <button type="button" onClick={onClose} disabled={busy} className="rounded-md border border-line bg-white px-3.5 py-2 text-xs font-semibold text-ink hover:bg-neutral-soft disabled:opacity-50">
            Hủy
          </button>
          <button type="button" onClick={() => onConfirm(account)} disabled={busy} className="inline-flex items-center gap-1.5 rounded-md bg-danger px-4 py-2 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-50">
            <Trash2 size={14} aria-hidden="true" />
            {busy ? "Đang xóa…" : "Xác nhận xóa Admin"}
          </button>
        </div>
      </div>
    </div>
  );
}

export default function AdminAccountsPage() {
  const { session } = useAuth();
  const [searchParams] = useSearchParams();
  const merchantQuery = searchParams.get("merchant")?.trim() || "";
  const [accounts, setAccounts] = useState([]);
  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [page, setPage] = useState(1);
  const [pageInfo, setPageInfo] = useState({ page: 1, pageSize: 20, totalCount: 0 });
  const [selection, setSelection] = useState({ query: "", id: null });
  const [lockAccountId, setLockAccountId] = useState(null);
  const [unlockAccountId, setUnlockAccountId] = useState(null);
  const [summaryData, setSummaryData] = useState(null);
  const [serverIsSuperAdmin, setServerIsSuperAdmin] = useState(false);
  const [showCreateAdmin, setShowCreateAdmin] = useState(false);
  const [deleteAdminTarget, setDeleteAdminTarget] = useState(null);
  const [deletingAdmin, setDeletingAdmin] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [tableMessage, setTableMessage] = useState("");
  const verificationRef = useRef(null);
  const lockRef = useRef(null);
  const unlockRef = useRef(null);

  const isSuperAdmin = serverIsSuperAdmin || Boolean(session?.isSuperAdmin);

  const loadAccounts = useCallback(async () => {
    setLoading(true); setLoadError("");
    try {
      const data = await getAdminAccounts({
        search, role: roleFilter,
        userStatus: statusFilter === "Đang khóa" ? "locked" : statusFilter === "Hoạt động" ? "active" : undefined,
        merchantStatus: reviewFilters[statusFilter], page,
      });
      const items = (data?.items || []).map(mapAccount);
      setAccounts(items);
      setSummaryData(data?.summary || null);
      setServerIsSuperAdmin(Boolean(data?.isCurrentUserSuperAdmin));
      setPageInfo({ page: data?.page || 1, pageSize: data?.pageSize || 20, totalCount: data?.totalCount || 0 });
      setSelection((current) => current.id ? current : { query: "", id: items.find((item) => item.merchantId)?.id || null });
      setLockAccountId((current) => current || items.find((item) => item.status !== "Đang khóa" && item.role !== "SuperAdmin" && item.role !== "Admin")?.id || null);
      setUnlockAccountId((current) => current || items.find((item) => item.status === "Đang khóa")?.id || null);
    } catch (error) { setAccounts([]); setLoadError(errorMessage(error)); }
    finally { setLoading(false); }
  }, [search, roleFilter, statusFilter, page]);

  useEffect(() => { const timer = window.setTimeout(loadAccounts, 250); return () => window.clearTimeout(timer); }, [loadAccounts]);

  const filteredAccounts = useMemo(() => {
    const normalizedSearch = search.trim().toLocaleLowerCase("vi-VN");
    return accounts.filter((account) => {
      const matchesSearch = !normalizedSearch || [account.name, account.email, account.businessName || ""]
        .some((value) => value.toLocaleLowerCase("vi-VN").includes(normalizedSearch));
      return matchesSearch
        && (roleFilter === "all" || account.role === roleFilter)
        && (statusFilter === "all" || account.status === statusFilter || account.verification === statusFilter);
    });
  }, [accounts, roleFilter, search, statusFilter]);

  const requestedMerchant = accounts.find((account) => account.merchantId
    && [account.id, account.name, account.businessName].includes(merchantQuery));
  const selectedAccountId = selection.query === merchantQuery
    ? selection.id
    : merchantQuery ? requestedMerchant?.id : selection.id;
  const selectedAccount = accounts.find((account) => account.id === selectedAccountId);
  const lockAccount = accounts.find((account) => account.id === lockAccountId) || accounts.find((item) => item.role !== "SuperAdmin") || null;
  const unlockAccount = accounts.find((account) => account.id === unlockAccountId) || accounts.find((item) => item.status === "Đang khóa") || null;
  const summary = [
    { label: "Tổng tài khoản", value: formatNumber(summaryData?.totalAccountsCount ?? 0), note: `${summaryData?.shopperCount ?? 0} shopper · ${summaryData?.merchantCount ?? 0} merchant · ${summaryData?.adminCount ?? 0} admin` },
    { label: "Merchant chờ xác minh", value: formatNumber(summaryData?.pendingMerchantVerificationCount ?? 0), note: "Cần kiểm tra hồ sơ thương hiệu" },
    { label: "Tài khoản đang khóa", value: formatNumber(summaryData?.lockedAccountsCount ?? 0), note: `${summaryData?.lockedShopperCount ?? 0} shopper · ${summaryData?.lockedMerchantCount ?? 0} merchant` },
  ];

  const focusPanel = (ref, controlId) => {
    window.setTimeout(() => {
      ref.current?.scrollIntoView({ behavior: "smooth", block: "center" });
      if (controlId) document.getElementById(controlId)?.focus({ preventScroll: true });
    }, 0);
  };

  const viewAccount = async (account) => {
    setSelection({ query: merchantQuery, id: account.id });
    focusPanel(verificationRef);
    try {
      const details = await getAdminAccountDetails(account.userId);
      setAccounts((current) => current.map((item) => item.id === account.id ? {
        ...item,
        merchantId: details?.merchantVerification?.merchantId ?? item.merchantId,
        businessName: details?.merchantVerification?.shopName ?? item.businessName,
        verification: verificationLabels[details?.merchantVerification?.status] ?? item.verification,
      } : item));
    } catch (error) {
      setTableMessage(errorMessage(error));
    }
  };

  const reviewMerchant = (account) => {
    setSelection({ query: merchantQuery, id: account.id });
    focusPanel(verificationRef, "verification-note");
  };

  const chooseLockTarget = (account) => {
    setLockAccountId(account.id);
    focusPanel(lockRef, "lock-reason");
  };

  const chooseUnlockTarget = (account) => {
    setUnlockAccountId(account.id);
    focusPanel(unlockRef, "unlock-reason");
  };

  const approveMerchant = async (account) => {
    try { await reviewMerchantVerification(account.merchantId, "approve"); await loadAccounts(); setTableMessage(`Đã duyệt ${account.name}.`); return true; }
    catch (error) { setTableMessage(errorMessage(error)); return false; }
  };

  const requestMoreEvidence = async (account, note) => {
    try { await reviewMerchantVerification(account.merchantId, "request_changes", note); await loadAccounts(); setTableMessage(`Đã yêu cầu bổ sung cho ${account.name}.`); return true; }
    catch (error) { setTableMessage(errorMessage(error)); return false; }
  };

  const rejectMerchant = async (account, note) => {
    try { await reviewMerchantVerification(account.merchantId, "reject", note); await loadAccounts(); setTableMessage(`Đã từ chối hồ sơ của ${account.name}.`); return true; }
    catch (error) { setTableMessage(errorMessage(error)); return false; }
  };

  const confirmLock = async (account, reason) => {
    try { await changeAdminAccountStatus(account.userId, "lock", reason, true); await loadAccounts(); setTableMessage(`Đã khóa ${account.name}.`); return true; }
    catch (error) { setTableMessage(errorMessage(error)); return false; }
  };

  const confirmUnlock = async (account, reason) => {
    try { await changeAdminAccountStatus(account.userId, "unlock", reason, true); await loadAccounts(); setTableMessage(`Đã mở khóa ${account.name}.`); return true; }
    catch (error) { setTableMessage(errorMessage(error)); return false; }
  };

  const confirmDeleteAdmin = async (account) => {
    setDeletingAdmin(true);
    try {
      await deleteAdminAccount(account.userId);
      setDeleteAdminTarget(null);
      await loadAccounts();
      setTableMessage(`Đã xóa tài khoản Admin "${account.name}" (${account.email}).`);
    } catch (error) {
      setDeleteAdminTarget(null);
      setTableMessage(errorMessage(error));
    } finally {
      setDeletingAdmin(false);
    }
  };

  return (
    <div>
      <header className="mb-[18px] flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="mb-1.5 flex items-center gap-2 text-[9px] font-bold tracking-wide text-primary">
            <span>QUẢN TRỊ / TÀI KHOẢN</span>
            {isSuperAdmin && (
              <span className="inline-flex items-center gap-1 rounded bg-primary px-1.5 py-0.5 text-[8px] font-bold text-white">
                <ShieldCheck size={10} aria-hidden="true" /> SUPER ADMIN
              </span>
            )}
          </p>
          <h1 className="font-serif text-[27px] leading-tight font-bold max-[500px]:text-[23px]">Người dùng &amp; nhà bán hàng</h1>
          <p className="mt-1.5 text-[10px] leading-4 text-muted">
            {isSuperAdmin
              ? "Xét duyệt thương hiệu, kiểm soát trạng thái tài khoản và quản lý đội ngũ Admin (thêm / khóa / xóa Admin)."
              : "Xét duyệt thương hiệu và kiểm soát trạng thái tài khoản."}
          </p>
        </div>
        {isSuperAdmin && (
          <button
            type="button"
            onClick={() => setShowCreateAdmin(true)}
            className="inline-flex items-center gap-1.5 rounded-md bg-primary px-3.5 py-2 text-[11px] font-semibold text-white shadow-sm transition hover:bg-[#501020] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
          >
            <UserPlus size={14} aria-hidden="true" />
            Thêm tài khoản Admin
          </button>
        )}
      </header>

      <section className="mb-4 grid grid-cols-3 gap-3.5 max-[800px]:grid-cols-2 max-[480px]:grid-cols-1" aria-label="Tổng quan tài khoản">
        {summary.map((item) => <StatCard key={item.label} {...item} />)}
      </section>

      <section className="mb-4 grid grid-cols-[minmax(0,1.15fr)_minmax(160px,1fr)_minmax(160px,1fr)] items-end gap-3 max-[800px]:grid-cols-2 max-[520px]:grid-cols-1" aria-label="Lọc tài khoản">
        <div>
          <label htmlFor="account-search" className="mb-1.5 block text-[10px] font-semibold">Tìm kiếm</label>
          <div className="relative"><Search size={13} className="pointer-events-none absolute top-2.5 left-2.5 text-muted" aria-hidden="true" /><input id="account-search" type="search" value={search} onChange={(event) => { setSearch(event.target.value); setPage(1); }} placeholder="Tên, email hoặc thương hiệu" className="w-full rounded-[5px] border border-line bg-white py-2 pr-3 pl-8 text-[10px] outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft" /></div>
        </div>
        <div>
          <label htmlFor="account-role" className="mb-1.5 block text-[10px] font-semibold">Vai trò</label>
          <select id="account-role" value={roleFilter} onChange={(event) => { setRoleFilter(event.target.value); setPage(1); }} className="w-full cursor-pointer rounded-[5px] border border-line bg-white px-2.5 py-2 text-[10px] outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft">
            <option value="all">Tất cả vai trò</option>
            <option value="Shopper">Shopper</option>
            <option value="Merchant">Merchant</option>
            <option value="Admin">Admin</option>
            <option value="SuperAdmin">Super Admin</option>
          </select>
        </div>
        <div><label htmlFor="account-status" className="mb-1.5 block text-[10px] font-semibold">Trạng thái</label><select id="account-status" value={statusFilter} onChange={(event) => { setStatusFilter(event.target.value); setPage(1); }} className="w-full cursor-pointer rounded-[5px] border border-line bg-white px-2.5 py-2 text-[10px] outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft"><option value="all">Tất cả trạng thái</option><option value="Hoạt động">Hoạt động</option><option value="Chờ xác minh">Chờ xác minh</option><option value="Cần bổ sung">Cần bổ sung</option><option value="Bị từ chối">Bị từ chối</option><option value="Đang khóa">Đang khóa</option></select></div>
      </section>

      <AdminCard title="Danh sách tài khoản">
        {tableMessage && <p className="mb-3 rounded-md bg-primary-soft px-3 py-2 text-[10px] text-primary" role="status">{tableMessage}</p>}
        {loadError && <p className="mb-3 rounded-md bg-danger/10 px-3 py-2 text-[10px] text-danger" role="alert">{loadError}</p>}
        {loading ? (
          <div className="rounded-md border border-dashed border-line px-4 py-8 text-center text-[11px] text-muted">Đang tải tài khoản…</div>
        ) : filteredAccounts.length ? (
          <AccountTable
            accounts={filteredAccounts}
            isSuperAdmin={isSuperAdmin}
            currentUserId={session?.accountId}
            onView={viewAccount}
            onReview={reviewMerchant}
            onLock={chooseLockTarget}
            onUnlock={chooseUnlockTarget}
            onDeleteAdmin={(account) => setDeleteAdminTarget(account)}
          />
        ) : (
          <div className="rounded-md border border-dashed border-line px-4 py-8 text-center text-[11px] text-muted">Không tìm thấy tài khoản phù hợp với bộ lọc.</div>
        )}
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 text-[9px] text-muted">
          <p>{pageInfo.totalCount ? `${(pageInfo.page - 1) * pageInfo.pageSize + 1}–${Math.min(pageInfo.page * pageInfo.pageSize, pageInfo.totalCount)} / ${formatNumber(pageInfo.totalCount)}` : "0"} tài khoản</p>
          <nav aria-label="Phân trang tài khoản" className="flex items-center gap-1"><button type="button" disabled={page <= 1} onClick={() => setPage((current) => Math.max(1, current - 1))} aria-label="Trang trước" className="rounded px-1.5 py-1 disabled:opacity-40">←</button><button type="button" aria-current="page" className="rounded bg-primary-soft px-1.5 py-1 font-semibold text-primary">{page}</button><button type="button" disabled={page * pageInfo.pageSize >= pageInfo.totalCount} onClick={() => setPage((current) => current + 1)} aria-label="Trang sau" className="rounded px-1.5 py-1 disabled:opacity-40">→</button><span className="ml-1">Trang {page}</span></nav>
        </div>
      </AdminCard>

      <div className="mt-4 grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)] items-start gap-4 max-[900px]:grid-cols-1">
        <div ref={verificationRef} className="min-w-0 scroll-mt-5">
          {selectedAccount ? <MerchantVerificationPanel key={selectedAccount.id} account={selectedAccount} onApprove={approveMerchant} onRequestMore={requestMoreEvidence} onReject={rejectMerchant} /> : (
            <AdminCard title="Hồ sơ merchant">
              <p role="status" className="text-[10px] leading-4 text-muted">Không tìm thấy hồ sơ merchant “{merchantQuery}” trong dữ liệu minh họa. Hãy chọn một tài khoản có trong danh sách để xem.</p>
            </AdminCard>
          )}
        </div>
        <div className="grid min-w-0 gap-4">
          <div ref={lockRef} className="scroll-mt-5">{lockAccount ? <LockAccountPanel key={lockAccount.id} account={lockAccount} onConfirm={confirmLock} /> : null}</div>
          <div ref={unlockRef} className="scroll-mt-5">{unlockAccount ? <UnlockAccountPanel key={unlockAccount.id} account={unlockAccount} onConfirm={confirmUnlock} /> : null}</div>
        </div>
      </div>
      <p className="mt-3 text-[9px] text-muted">Dữ liệu và các thao tác quản trị được đồng bộ với dịch vụ tài khoản.</p>

      {showCreateAdmin && (
        <CreateAdminModal
          onClose={() => setShowCreateAdmin(false)}
          onCreated={async (created) => {
            setShowCreateAdmin(false);
            await loadAccounts();
            setTableMessage(`Đã tạo tài khoản Admin mới: ${created.displayName} (${created.email}).`);
          }}
        />
      )}

      {deleteAdminTarget && (
        <DeleteAdminModal
          account={deleteAdminTarget}
          busy={deletingAdmin}
          onClose={() => setDeleteAdminTarget(null)}
          onConfirm={confirmDeleteAdmin}
        />
      )}
    </div>
  );
}
