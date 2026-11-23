import { ShieldCheck } from "lucide-react";
import DataTable from "../DataTable";

function StatusBadge({ status }) {
  const color = status === "Hoạt động" || status === "Đã xác minh"
    ? "bg-success-soft text-success"
    : status === "Đang khóa"
      ? "bg-warning-soft text-warning"
      : "bg-warning-soft text-warning";
  return <span className={`inline-flex whitespace-nowrap rounded-[5px] px-2 py-1 text-[9px] font-semibold ${color}`}>{status}</span>;
}

function RoleBadge({ role }) {
  if (role === "SuperAdmin") {
    return (
      <span className="inline-flex items-center gap-1 whitespace-nowrap rounded-[5px] bg-primary px-2 py-1 text-[9px] font-bold text-white">
        <ShieldCheck size={11} aria-hidden="true" />
        Super Admin
      </span>
    );
  }
  if (role === "Admin") {
    return (
      <span className="inline-flex whitespace-nowrap rounded-[5px] bg-primary-soft px-2 py-1 text-[9px] font-semibold text-primary">
        Admin
      </span>
    );
  }
  return <span className="text-[10px] text-ink">{role}</span>;
}

export default function AccountTable({
  accounts = [],
  isSuperAdmin = false,
  currentUserId = null,
  onView,
  onReview,
  onLock,
  onUnlock,
  onDeleteAdmin,
}) {
  const columns = [
    { key: "name", label: "Tài khoản", render: (account) => <span className="font-medium text-ink">{account.name}</span> },
    { key: "role", label: "Vai trò", render: (account) => <RoleBadge role={account.role} /> },
    { key: "email", label: "Email" },
    { key: "verification", label: "Xác minh", render: (account) => <StatusBadge status={account.verification} /> },
    { key: "status", label: "Trạng thái", render: (account) => <StatusBadge status={account.status} /> },
    {
      key: "actions",
      label: "Thao tác",
      render: (account) => {
        if (account.role === "SuperAdmin") {
          return (
            <span className="inline-flex items-center gap-2 whitespace-nowrap">
              <span className="rounded bg-primary-soft/70 px-1.5 py-0.5 text-[9px] font-semibold text-primary">Được bảo vệ</span>
              <button type="button" onClick={() => onView(account)} className="text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary">
                Xem quyền
              </button>
            </span>
          );
        }

        if (account.role === "Admin") {
          const canManageAdmin = isSuperAdmin && Number(account.userId) !== Number(currentUserId);
          if (!canManageAdmin) {
            return (
              <button type="button" onClick={() => onView(account)} className="whitespace-nowrap text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary">
                Xem quyền
              </button>
            );
          }
          return (
            <span className="inline-flex items-center gap-2 whitespace-nowrap">
              <button type="button" onClick={() => onView(account)} className="text-ink hover:text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary">
                Xem
              </button>
              <span aria-hidden="true">·</span>
              {account.status === "Đang khóa" ? (
                <button type="button" onClick={() => onUnlock(account)} className="text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary">
                  Mở khóa
                </button>
              ) : (
                <button type="button" onClick={() => onLock(account)} className="text-ink hover:text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary">
                  Khóa
                </button>
              )}
              {onDeleteAdmin && (
                <>
                  <span aria-hidden="true">·</span>
                  <button type="button" onClick={() => onDeleteAdmin(account)} className="font-semibold text-danger hover:underline focus-visible:outline-2 focus-visible:outline-danger">
                    Xóa Admin
                  </button>
                </>
              )}
            </span>
          );
        }

        if (account.status === "Đang khóa") return <button type="button" onClick={() => onUnlock(account)} className="whitespace-nowrap text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary">Mở khóa →</button>;
        if (account.role === "Merchant" && account.status === "Chờ xác minh") return <button type="button" onClick={() => onReview(account)} className="whitespace-nowrap text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary">Xét duyệt →</button>;
        return <span className="inline-flex items-center gap-2 whitespace-nowrap"><button type="button" onClick={() => onView(account)} className="text-ink hover:text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary">Xem</button><span aria-hidden="true">·</span><button type="button" onClick={() => onLock(account)} className="text-ink hover:text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary">Khóa</button></span>;
      },
    },
  ];

  return <DataTable columns={columns} rows={accounts} rowKey="id" />;
}
