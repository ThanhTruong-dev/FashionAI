import { useMemo, useRef, useState } from "react";
import { Search } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import AdminCard from "../../components/admin/AdminCard";
import StatCard from "../../components/admin/StatCard";
import AccountTable from "../../components/admin/accounts/AccountTable";
import { LockAccountPanel, UnlockAccountPanel } from "../../components/admin/accounts/AccountActionPanels";
import MerchantVerificationPanel from "../../components/admin/accounts/MerchantVerificationPanel";
import { initialAdminAccounts } from "../../mocks/adminAccounts";

const formatNumber = new Intl.NumberFormat("vi-VN");

export default function AdminAccountsPage() {
  const [searchParams] = useSearchParams();
  const merchantQuery = searchParams.get("merchant")?.trim() || "";
  const [accounts, setAccounts] = useState(initialAdminAccounts);
  const [search, setSearch] = useState("");
  const [roleFilter, setRoleFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");
  const [selection, setSelection] = useState({ query: "", id: "moc-wear" });
  const [lockAccountId, setLockAccountId] = useState("tuan-huy");
  const [unlockAccountId, setUnlockAccountId] = useState("urban-demo");
  const [pendingMerchantCount, setPendingMerchantCount] = useState(6);
  const [lockedAccountCount, setLockedAccountCount] = useState(18);
  const [tableMessage, setTableMessage] = useState("");
  const verificationRef = useRef(null);
  const lockRef = useRef(null);
  const unlockRef = useRef(null);

  const filteredAccounts = useMemo(() => {
    const normalizedSearch = search.trim().toLocaleLowerCase("vi-VN");
    return accounts.filter((account) => {
      const matchesSearch = !normalizedSearch || [account.name, account.email, account.businessName || ""]
        .some((value) => value.toLocaleLowerCase("vi-VN").includes(normalizedSearch));
      return matchesSearch
        && (roleFilter === "all" || account.role === roleFilter)
        && (statusFilter === "all" || account.status === statusFilter);
    });
  }, [accounts, roleFilter, search, statusFilter]);

  const requestedMerchant = accounts.find((account) => account.role === "Merchant"
    && [account.id, account.name, account.businessName].includes(merchantQuery));
  const selectedAccountId = selection.query === merchantQuery
    ? selection.id
    : merchantQuery ? requestedMerchant?.id : "moc-wear";
  const selectedAccount = accounts.find((account) => account.id === selectedAccountId);
  const lockAccount = accounts.find((account) => account.id === lockAccountId) || accounts[0];
  const unlockAccount = accounts.find((account) => account.id === unlockAccountId) || accounts[0];
  const summary = [
    { label: "Tổng tài khoản", value: "1.328", note: "1.260 shopper · 60 merchant · 8 admin" },
    { label: "Merchant chờ xác minh", value: formatNumber.format(pendingMerchantCount), note: "Cần kiểm tra hồ sơ thương hiệu" },
    { label: "Tài khoản đang khóa", value: formatNumber.format(lockedAccountCount), note: "16 shopper · 2 merchant · Dữ liệu mẫu" },
  ];

  const focusPanel = (ref, controlId) => {
    window.setTimeout(() => {
      ref.current?.scrollIntoView({ behavior: "smooth", block: "center" });
      if (controlId) document.getElementById(controlId)?.focus({ preventScroll: true });
    }, 0);
  };

  const viewAccount = (account) => {
    setSelection({ query: merchantQuery, id: account.id });
    focusPanel(verificationRef);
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

  const approveMerchant = (account) => {
    setAccounts((current) => current.map((item) => item.id === account.id
      ? { ...item, verification: "Đã xác minh", status: "Hoạt động" }
      : item));
    setPendingMerchantCount((count) => Math.max(0, count - 1));
    setTableMessage(`Đã duyệt ${account.name} trong dữ liệu minh họa cục bộ.`);
  };

  const requestMoreEvidence = (account, note) => {
    setAccounts((current) => current.map((item) => item.id === account.id
      ? { ...item, verification: "Cần bổ sung", reviewNote: note }
      : item));
    setTableMessage(`Đã ghi nhận yêu cầu bổ sung cho ${account.name} trong dữ liệu minh họa cục bộ.`);
  };

  const confirmLock = (account, reason) => {
    if (account.status !== "Đang khóa") setLockedAccountCount((count) => count + 1);
    setAccounts((current) => current.map((item) => item.id === account.id
      ? { ...item, status: "Đang khóa", lockReason: reason }
      : item));
    setTableMessage(`Đã cập nhật trạng thái ${account.name} trong dữ liệu minh họa cục bộ.`);
  };

  const confirmUnlock = (account, reason) => {
    if (account.status === "Đang khóa") setLockedAccountCount((count) => Math.max(0, count - 1));
    setAccounts((current) => current.map((item) => item.id === account.id
      ? { ...item, status: "Hoạt động", unlockReason: reason }
      : item));
    setTableMessage(`Đã cập nhật trạng thái ${account.name} trong dữ liệu minh họa cục bộ.`);
  };

  return (
    <div>
      <header className="mb-[18px]">
        <p className="mb-1.5 text-[9px] font-bold tracking-wide text-primary">QUẢN TRỊ / TÀI KHOẢN</p>
        <h1 className="font-serif text-[27px] leading-tight font-bold max-[500px]:text-[23px]">Người dùng &amp; nhà bán hàng</h1>
        <p className="mt-1.5 text-[10px] leading-4 text-muted">Dữ liệu minh họa · Xét duyệt thương hiệu và kiểm soát trạng thái tài khoản.</p>
      </header>

      <section className="mb-4 grid grid-cols-3 gap-3.5 max-[800px]:grid-cols-2 max-[480px]:grid-cols-1" aria-label="Tổng quan tài khoản">
        {summary.map((item) => <StatCard key={item.label} {...item} />)}
      </section>

      <section className="mb-4 grid grid-cols-[minmax(0,1.15fr)_minmax(160px,1fr)_minmax(160px,1fr)] items-end gap-3 max-[800px]:grid-cols-2 max-[520px]:grid-cols-1" aria-label="Lọc tài khoản">
        <div>
          <label htmlFor="account-search" className="mb-1.5 block text-[10px] font-semibold">Tìm kiếm</label>
          <div className="relative"><Search size={13} className="pointer-events-none absolute top-2.5 left-2.5 text-muted" aria-hidden="true" /><input id="account-search" type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Tên, email hoặc thương hiệu" className="w-full rounded-[5px] border border-line bg-white py-2 pr-3 pl-8 text-[10px] outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft" /></div>
        </div>
        <div><label htmlFor="account-role" className="mb-1.5 block text-[10px] font-semibold">Vai trò</label><select id="account-role" value={roleFilter} onChange={(event) => setRoleFilter(event.target.value)} className="w-full cursor-pointer rounded-[5px] border border-line bg-white px-2.5 py-2 text-[10px] outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft"><option value="all">Tất cả vai trò</option><option value="Shopper">Shopper</option><option value="Merchant">Merchant</option><option value="Admin">Admin</option></select></div>
        <div><label htmlFor="account-status" className="mb-1.5 block text-[10px] font-semibold">Trạng thái</label><select id="account-status" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} className="w-full cursor-pointer rounded-[5px] border border-line bg-white px-2.5 py-2 text-[10px] outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft"><option value="all">Tất cả trạng thái</option><option value="Hoạt động">Hoạt động</option><option value="Chờ xác minh">Chờ xác minh</option><option value="Đang khóa">Đang khóa</option></select></div>
      </section>

      <AdminCard title="Danh sách tài khoản">
        {tableMessage && <p className="mb-3 rounded-md bg-primary-soft px-3 py-2 text-[10px] text-primary" role="status">{tableMessage}</p>}
        {filteredAccounts.length ? <AccountTable accounts={filteredAccounts} onView={viewAccount} onReview={reviewMerchant} onLock={chooseLockTarget} onUnlock={chooseUnlockTarget} /> : <div className="rounded-md border border-dashed border-line px-4 py-8 text-center text-[11px] text-muted">Không tìm thấy tài khoản phù hợp với bộ lọc.</div>}
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 text-[9px] text-muted">
          <p>{formatNumber.format(filteredAccounts.length)} / 1.328 tài khoản · Dữ liệu mẫu</p>
          <nav aria-label="Phân trang dữ liệu minh họa" className="flex items-center gap-1"><button type="button" disabled aria-label="Trang trước" className="rounded px-1.5 py-1 disabled:opacity-40">←</button><button type="button" aria-current="page" className="rounded bg-primary-soft px-1.5 py-1 font-semibold text-primary">1</button><button type="button" disabled aria-label="Trang sau, dữ liệu mẫu chỉ có một trang" className="rounded px-1.5 py-1 disabled:opacity-40">→</button><span className="ml-1">Trang mẫu 1/1</span></nav>
        </div>
      </AdminCard>

      <div className="mt-4 grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)] items-start gap-4 max-[900px]:grid-cols-1">
        <div ref={verificationRef} className="min-w-0 scroll-mt-5">
          {selectedAccount ? <MerchantVerificationPanel key={selectedAccount.id} account={selectedAccount} onApprove={approveMerchant} onRequestMore={requestMoreEvidence} /> : (
            <AdminCard title="Hồ sơ merchant">
              <p role="status" className="text-[10px] leading-4 text-muted">Không tìm thấy hồ sơ merchant “{merchantQuery}” trong dữ liệu minh họa. Hãy chọn một tài khoản có trong danh sách để xem.</p>
            </AdminCard>
          )}
        </div>
        <div className="grid min-w-0 gap-4">
          <div ref={lockRef} className="scroll-mt-5"><LockAccountPanel key={lockAccount.id} account={lockAccount} onConfirm={confirmLock} /></div>
          <div ref={unlockRef} className="scroll-mt-5"><UnlockAccountPanel key={unlockAccount.id} account={unlockAccount} onConfirm={confirmUnlock} /></div>
        </div>
      </div>
      <p className="mt-3 text-[9px] text-muted">Các thao tác trên trang này chỉ cập nhật dữ liệu minh họa cục bộ; chưa kết nối dịch vụ tài khoản.</p>
    </div>
  );
}
