import DataTable from "../DataTable";

function StatusBadge({ status }) {
  const color = status === "Hoạt động" || status === "Đã xác minh"
    ? "bg-success-soft text-success"
    : status === "Đang khóa"
      ? "bg-warning-soft text-warning"
      : "bg-warning-soft text-warning";
  return <span className={`inline-flex whitespace-nowrap rounded-[5px] px-2 py-1 text-[9px] font-semibold ${color}`}>{status}</span>;
}

export default function AccountTable({ accounts = [], onView, onReview, onLock, onUnlock }) {
  const columns = [
    { key: "name", label: "Tài khoản", render: (account) => <span className="font-medium text-ink">{account.name}</span> },
    { key: "role", label: "Vai trò" },
    { key: "email", label: "Email mẫu" },
    { key: "verification", label: "Xác minh", render: (account) => <StatusBadge status={account.verification} /> },
    { key: "status", label: "Trạng thái", render: (account) => <StatusBadge status={account.status} /> },
    {
      key: "actions",
      label: "Thao tác",
      render: (account) => {
        if (account.status === "Đang khóa") return <button type="button" onClick={() => onUnlock(account)} className="whitespace-nowrap text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary">Mở khóa →</button>;
        if (account.role === "Merchant" && account.status === "Chờ xác minh") return <button type="button" onClick={() => onReview(account)} className="whitespace-nowrap text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary">Xét duyệt →</button>;
        if (account.role === "Admin") return <button type="button" onClick={() => onView(account)} className="whitespace-nowrap text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary">Xem quyền</button>;
        return <span className="inline-flex items-center gap-2 whitespace-nowrap"><button type="button" onClick={() => onView(account)} className="text-ink hover:text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary">Xem</button><span aria-hidden="true">·</span><button type="button" onClick={() => onLock(account)} className="text-ink hover:text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary">Khóa</button></span>;
      },
    },
  ];

  return <DataTable columns={columns} rows={accounts} rowKey="id" />;
}
