import { useState } from "react";
import { Link } from "react-router-dom";
import AdminIcon from "../../components/admin/AdminIcon";
import StatCard from "../../components/admin/StatCard";
import AdminCard from "../../components/admin/AdminCard";
import DataTable from "../../components/admin/DataTable";
import StatusBadge from "../../components/admin/StatusBadge";
import ProgressRow from "../../components/admin/ProgressRow";
import {
  reports,
  merchants,
  masterGroups,
  stats,
  reportStatuses,
  openReportCount,
} from "../../mocks/admin";

const buttonClass =
  "inline-flex items-center whitespace-nowrap rounded-[5px] border border-line bg-white px-2.5 py-1.5 text-[11px] font-semibold hover:border-context hover:bg-primary-soft";
const reportColumns = [
  {
    key: "subject",
    label: "Báo cáo",
    render: (report) => `${report.id} · ${report.subject}`,
  },
  { key: "reason", label: "Lý do" },
  { key: "time", label: "Thời điểm" },
  {
    key: "status",
    label: "Trạng thái",
    render: (report) => <StatusBadge status={report.status} />,
  },
];
const merchantColumns = [
  { key: "name", label: "Thương hiệu" },
  { key: "date", label: "Ngày gửi" },
  { key: "check", label: "Kiểm tra tiếp theo" },
  {
    key: "action",
    label: "Thao tác",
    render: (merchant) => (
      <Link
        className="hover:text-primary hover:underline"
        to={`/admin/accounts?merchant=${encodeURIComponent(merchant.name)}`}
      >
        Xét duyệt →
      </Link>
    ),
  },
];

export default function AdminDashboard() {
  const [period, setPeriod] = useState("today");
  return (
    <div>
      <div className="mb-[22px] flex items-center justify-between gap-[18px] max-[450px]:items-start">
        <div>
          <p className="mb-2 text-[10px] font-bold text-primary">
            ADMIN CONSOLE / OPERATIONS
          </p>
          <h1 className="mb-2 font-serif text-[30px] leading-tight font-bold max-[450px]:text-[25px]">
            Tổng quan vận hành
          </h1>
          <p className="text-xs text-muted">
            09/10/2026 · 09:30 · Toàn bộ số liệu là dữ liệu minh họa, không phải
            thống kê trực tiếp.
          </p>
        </div>
        <label>
          <span className="sr-only">Khoảng thời gian</span>
          <select
            className="cursor-pointer rounded-[5px] border border-line bg-white px-[9px] py-[7px] text-[11px]"
            value={period}
            onChange={(event) => setPeriod(event.target.value)}
          >
            <option value="today">Hôm nay</option>
            <option value="week">7 ngày qua</option>
            <option value="month">Tháng này</option>
          </select>
        </label>
      </div>
      {period !== "today" && (
        <p
          className="mb-[18px] rounded-md bg-primary-soft px-4 py-3 text-xs text-primary"
          role="status"
        >
          Bản minh họa chỉ có bộ số liệu ngày 09/10/2026; chưa có thống kê cho
          khoảng thời gian này.
        </p>
      )}
      <section
        className="mb-[22px] grid grid-cols-4 gap-3.5 max-[900px]:grid-cols-2"
        aria-label="Chỉ số vận hành"
      >
        {stats.map((stat) => (
          <StatCard key={stat.label} {...stat} />
        ))}
      </section>
      <div className="grid grid-cols-[minmax(0,1.84fr)_minmax(0,1fr)] items-start gap-x-5 gap-y-[22px] max-[1100px]:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)] max-[1100px]:gap-4 max-[900px]:grid-cols-1">
        <AdminCard
          title="Hàng đợi cần chú ý"
          action={
            <Link className={buttonClass} to="/admin/moderation">
              Mở kiểm duyệt →
            </Link>
          }
        >
          <DataTable columns={reportColumns} rows={reports} />
          <p className="mt-4 text-[10px] text-muted-note">
            Ưu tiên theo mức độ rủi ro và thời điểm báo cáo; không tự động gỡ
            nội dung.
          </p>
        </AdminCard>
        <AdminCard title={`Trạng thái ${openReportCount} báo cáo mở`}>
          {reportStatuses.map((status) => (
            <ProgressRow
              key={status.label}
              {...status}
              total={openReportCount}
            />
          ))}
          <div className="mt-4 border-t border-divider pt-4">
            <p className="mb-4 text-[11px] text-muted-note">
              18 tài khoản đang khóa: 16 shopper và 2 merchant.
            </p>
            <Link className={buttonClass} to="/admin/accounts">
              Quản lý tài khoản →
            </Link>
          </div>
        </AdminCard>
        <AdminCard
          title="Nhà bán hàng chờ xác minh"
          action={
            <StatusBadge tone="warning">{merchants.length} hồ sơ</StatusBadge>
          }
        >
          <DataTable
            columns={merchantColumns}
            rows={merchants.slice(0, 3)}
            rowKey="name"
          />
          <Link
            className="mt-4 inline-block text-[10px] text-primary hover:underline"
            to="/admin/accounts"
          >
            Xem tất cả {merchants.length} hồ sơ →
          </Link>
          <p className="mt-4 text-[10px] text-muted-note">
            Merchant: 52 đã xác minh hoạt động + 6 chờ xác minh + 2 đang khóa =
            60.
          </p>
        </AdminCard>
        <AdminCard title="Master Data">
          <p className="mt-4 text-[10px] text-muted-note">
            Phạm vi giả định: 3 nhóm dữ liệu nền.
          </p>
          <div className="mt-5 grid gap-[22px]">
            {masterGroups.map((group) => (
              <div className="flex items-start gap-3" key={group.name}>
                <AdminIcon className="shrink-0" name={group.icon} />
                <div>
                  <strong className="block text-[11px]">{group.name}</strong>
                  <small className="block text-[10px] text-muted-note">
                    {group.count} · Đang hoạt động
                  </small>
                </div>
                <span
                  className="ml-auto whitespace-nowrap text-[11px] text-muted"
                  title="Master Data chưa được triển khai trong bản demo."
                >
                  Chưa triển khai
                </span>
              </div>
            ))}
          </div>
          <p className="mt-4 border-t border-divider pt-4 text-[10px] text-muted-note">
            Thay đổi dữ liệu nền được kiểm tra trước khi lưu để tránh ảnh hưởng
            hồ sơ và sản phẩm đã gắn.
          </p>
        </AdminCard>
      </div>
    </div>
  );
}
