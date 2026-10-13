import { useState } from 'react';
import AdminIcon from '../../components/admin/AdminIcon';
import { reports, merchants, masterGroups } from './demoData';

function StatusBadge({ status }) {
  const tone = status === 'Đang xem xét' ? 'bg-[#f5ebed] text-[#68182c]' : status === 'Chờ xử lý' ? 'bg-[#fff8e7] text-[#9b4907]' : 'bg-[#f5f2f1] text-[#696260]';
  return <span className={`inline-block whitespace-nowrap rounded-[5px] px-2 py-1 text-[10px] font-semibold ${tone}`}>{status}</span>;
}

export default function AdminDashboard() {
  const [period, setPeriod] = useState('today');
  const stats = [
    ['Tổng tài khoản', '1.328', '1.260 shopper · 60 merchant · 8 admin'],
    ['Báo cáo chưa giải quyết', '18', '11 bài đăng · 5 bình luận · 2 hình ảnh'],
    ['Merchant cần xét duyệt', '6', 'Trong tổng 60 nhà bán hàng'],
    ['Báo cáo xử lý hôm nay', '7', 'Tách khỏi 18 báo cáo đang mở'],
  ];
  return (
    <div className="">
      <div className="mb-[22px] flex items-center justify-between gap-[18px] [&_h1]:mb-2 [&_h1]:font-[Georgia,serif] [&_h1]:text-[30px] [&_h1]:leading-tight [&_h1]:font-bold max-[450px]:items-start max-[450px]:[&_h1]:text-[25px]">
        <div><p className="mb-2 text-[10px] font-bold text-[#68182c]">ADMIN CONSOLE / OPERATIONS</p><h1>Tổng quan vận hành</h1><p className="text-xs text-[#807977]">09/10/2026 · 09:30 · Toàn bộ số liệu là dữ liệu minh họa, không phải thống kê trực tiếp.</p></div>
        <label className="[&_select]:cursor-pointer [&_select]:rounded-[5px] [&_select]:border [&_select]:border-[#e8e2df] [&_select]:bg-white [&_select]:px-[9px] [&_select]:py-[7px] [&_select]:text-[11px]"><span className="sr-only">Khoảng thời gian</span><select value={period} onChange={event => setPeriod(event.target.value)}><option value="today">Hôm nay</option><option value="week">7 ngày qua</option><option value="month">Tháng này</option></select></label>
      </div>
      {period !== 'today' && <p className="mb-[18px] rounded-md bg-[#f5ebed] px-4 py-3 text-xs text-[#68182c]" role="status">Bản minh họa chỉ có bộ số liệu ngày 09/10/2026; chưa có thống kê cho khoảng thời gian này.</p>}
      <section className="mb-[22px] grid grid-cols-4 gap-3.5 max-[900px]:grid-cols-2" aria-label="Chỉ số vận hành">{stats.map(([label, value, note]) => <article className="rounded-[10px] border border-[#e8e2df] bg-white p-5 [&>p]:text-[11px] [&>p]:text-[#807977] [&_strong]:my-2 [&_strong]:block [&_strong]:text-[27px] [&_strong]:leading-[1.3] [&_strong]:font-semibold [&_small]:block [&_small]:text-[10px] [&_small]:text-[#807977] max-[1100px]:p-[15px] max-[450px]:p-3 max-[450px]:[&_strong]:text-2xl" key={label}><p>{label}</p><strong>{value}</strong><small>{note}</small></article>)}</section>
      <div className="grid grid-cols-[minmax(0,1.84fr)_minmax(0,1fr)] items-start gap-x-5 gap-y-[22px] max-[1100px]:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)] max-[1100px]:gap-4 max-[900px]:grid-cols-1">
        <section className="min-w-0 rounded-[10px] border border-[#e8e2df] bg-white p-5 [&_h2]:m-0 [&_h2]:text-[17px] [&_h2]:font-semibold max-[1100px]:p-4">
          <div className="mb-4 flex items-center justify-between gap-3 max-[1100px]:flex-wrap max-[1100px]:items-start"><h2>Hàng đợi cần chú ý</h2></div>
          <div className="overflow-x-auto rounded-[7px] border border-[#e8e2df] [&_table]:w-full [&_table]:border-collapse [&_table]:text-left [&_table]:text-[10px] [&_th]:bg-[#f6f3f2] [&_th]:font-medium [&_th]:text-[#746c69] [&_th]:px-2.5 [&_th]:py-[13px] [&_th]:align-middle [&_td]:h-[49px] [&_td]:px-2.5 [&_td]:py-[13px] [&_td]:align-middle [&_tbody_tr+tr]:border-t [&_tbody_tr+tr]:border-[#eee8e5] max-[450px]:[&_table]:min-w-[470px]"><table><thead><tr><th>Báo cáo</th><th>Lý do</th><th>Thời điểm</th><th>Trạng thái</th></tr></thead><tbody>{reports.map(report => <tr key={report.id}><td>{report.id} · {report.subject}</td><td>{report.reason}</td><td>{report.time}</td><td><StatusBadge status={report.status} /></td></tr>)}</tbody></table></div>
          <p className="mt-4 text-[10px] text-[#827b78]">Ưu tiên theo mức độ rủi ro và thời điểm báo cáo; không tự động gỡ nội dung.</p>
        </section>
        <section className="min-w-0 rounded-[10px] border border-[#e8e2df] bg-white p-5 [&_h2]:m-0 [&_h2]:text-[17px] [&_h2]:font-semibold max-[1100px]:p-4 [&_h2]:mb-[18px]">
          <h2>Trạng thái 18 báo cáo mở</h2>
          {[['Chờ xử lý', 11, 'bg-[#242424]'], ['Đang xem xét', 4, 'bg-[#68182c]'], ['Cần thêm ngữ cảnh', 3, 'bg-[#e7d7dd]']].map(([label, count, color]) => <div className="mb-[17px] [&>div:first-child]:mb-[7px] [&>div:first-child]:flex [&>div:first-child]:justify-between [&>div:first-child]:text-[11px]" key={label}><div><span>{label}</span><strong>{count}</strong></div><div className="h-2 overflow-hidden rounded-lg bg-[#f5f2f1] [&_span]:block [&_span]:h-full [&_span]:rounded-[inherit]" role="progressbar" aria-label={label} aria-valuenow={count} aria-valuemin={0} aria-valuemax={18}><span className={color} style={{ width: `${count / 18 * 100}%` }} /></div></div>)}
          <div className="mt-4 border-t border-[#eee8e5] pt-4 [&>p]:mb-4 [&>p]:text-[11px] [&>p]:text-[#827b78]"><p>18 tài khoản đang khóa: 16 shopper và 2 merchant.</p></div>
        </section>
        <section className="min-w-0 rounded-[10px] border border-[#e8e2df] bg-white p-5 [&_h2]:m-0 [&_h2]:text-[17px] [&_h2]:font-semibold max-[1100px]:p-4">
          <div className="mb-4 flex items-center justify-between gap-3 max-[1100px]:flex-wrap max-[1100px]:items-start"><h2>Nhà bán hàng chờ xác minh</h2><span className="inline-block whitespace-nowrap rounded-[5px] px-2 py-1 text-[10px] font-semibold bg-[#fff8e7] text-[#9b4907]">6 hồ sơ</span></div>
          <div className="overflow-x-auto rounded-[7px] border border-[#e8e2df] [&_table]:w-full [&_table]:border-collapse [&_table]:text-left [&_table]:text-[10px] [&_th]:bg-[#f6f3f2] [&_th]:font-medium [&_th]:text-[#746c69] [&_th]:px-2.5 [&_th]:py-[13px] [&_th]:align-middle [&_td]:h-[49px] [&_td]:px-2.5 [&_td]:py-[13px] [&_td]:align-middle [&_tbody_tr+tr]:border-t [&_tbody_tr+tr]:border-[#eee8e5] max-[450px]:[&_table]:min-w-[470px]"><table><thead><tr><th>Thương hiệu</th><th>Ngày gửi</th><th>Kiểm tra tiếp theo</th></tr></thead><tbody>{merchants.slice(0, 3).map(merchant => <tr key={merchant.name}><td>{merchant.name}</td><td>{merchant.date}</td><td>{merchant.check}</td></tr>)}</tbody></table></div>
          
          <p className="mt-4 text-[10px] text-[#827b78]">Merchant: 52 đã xác minh hoạt động + 6 chờ xác minh + 2 đang khóa = 60.</p>
        </section>
        <section className="min-w-0 rounded-[10px] border border-[#e8e2df] bg-white p-5 [&_h2]:m-0 [&_h2]:text-[17px] [&_h2]:font-semibold max-[1100px]:p-4">
          <h2>Master Data</h2><p className="mt-4 text-[10px] text-[#827b78]">Phạm vi giả định: 3 nhóm dữ liệu nền.</p>
          <div className="mt-5 grid gap-[22px] [&>div]:flex [&>div]:items-start [&>div]:gap-3 [&_svg]:shrink-0 [&_strong]:block [&_strong]:text-[11px] [&_small]:block [&_small]:text-[10px] [&_small]:text-[#827b78]">{masterGroups.map(group => <div key={group.name}><AdminIcon name={group.icon} /><div><strong>{group.name}</strong><small>{group.count} · Đang hoạt động</small></div></div>)}</div>
          <p className="mt-4 text-[10px] text-[#827b78] mt-4 border-t border-[#eee8e5] pt-4 [&>p]:mb-4 [&>p]:text-[11px] [&>p]:text-[#827b78]">Thay đổi dữ liệu nền được kiểm tra trước khi lưu để tránh ảnh hưởng hồ sơ và sản phẩm đã gắn.</p>
        </section>
      </div>
    </div>
  );
}
