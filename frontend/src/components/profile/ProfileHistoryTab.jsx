import { ExternalLink, Eye, History, RefreshCw, X } from "lucide-react";
import Badge from "../common/Badge";
import Button from "../common/Button";
import Card from "../common/Card";
import RecommendationFeedback from "../recommendation/RecommendationFeedback";
import formatPrice from "../../utils/formatPrice";

export default function ProfileHistoryTab({
  historyItems,
  loadingHistory,
  historyError,
  selectedHistoryDetail,
  loadingDetail,
  setSelectedHistoryDetail,
  onReload,
  onViewDetail,
  formatDate,
}) {
  return (
    <div className="mt-6 space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold text-ink">Lịch sử phân tích & gợi ý trang phục</h2>
        <Button
          variant="outline"
          size="sm"
          icon={<RefreshCw size={13} />}
          onClick={onReload}
          loading={loadingHistory}
        >
          Làm mới
        </Button>
      </div>

      {historyError && (
        <div className="rounded-md border border-danger/20 bg-danger/5 p-4 text-xs text-danger flex items-center justify-between">
          <span>{historyError}</span>
          <button type="button" onClick={onReload} className="underline font-semibold">Thử lại</button>
        </div>
      )}

      {loadingHistory ? (
        <Card className="p-8 text-center text-xs text-muted">
          Đang tải lịch sử từ SQL Server...
        </Card>
      ) : historyItems.length === 0 ? (
        <Card className="p-8 text-center">
          <History size={32} className="mx-auto text-muted mb-2" />
          <h3 className="text-sm font-semibold text-ink">Chưa có lịch sử gợi ý</h3>
          <p className="text-xs text-muted mt-1 max-w-sm mx-auto">
            Khi bạn hoàn tất một lần tư vấn với AI Stylist, lịch sử các gợi ý sẽ được lưu tự động tại đây.
          </p>
          <Button to="/ai-stylist" size="sm" className="mt-4">
            Bắt đầu phiên AI Stylist
          </Button>
        </Card>
      ) : (
        <div className="space-y-3">
          {historyItems.map((hist) => (
            <Card key={hist.id} className="p-4 flex flex-wrap items-center justify-between gap-4">
              <div>
                <div className="flex items-center gap-2">
                  <strong className="text-sm font-semibold text-ink">
                    Lần chạy #{hist.id}
                  </strong>
                  <Badge variant={hist.status === "completed" ? "success" : "neutral"}>
                    {hist.status === "completed" ? "Hoàn thành" : hist.status}
                  </Badge>
                  {hist.body_shape && (
                    <span className="text-[11px] font-medium text-primary bg-primary-soft px-2 py-0.5 rounded">
                      Dáng: {hist.body_shape}
                    </span>
                  )}
                </div>
                <p className="mt-1 text-xs text-muted">
                  Thời điểm: {formatDate(hist.created_at)} · {hist.item_count || 0} sản phẩm gợi ý
                </p>
                {hist.preferences_summary && (
                  <p className="mt-0.5 text-xs text-ink">
                    Tiêu chí: {hist.preferences_summary}
                  </p>
                )}
              </div>

              <Button
                variant="outline"
                size="sm"
                icon={<Eye size={13} />}
                onClick={() => onViewDetail(hist.id)}
                loading={loadingDetail && selectedHistoryDetail?.id === hist.id}
              >
                Xem chi tiết
              </Button>
            </Card>
          ))}
        </div>
      )}

      {selectedHistoryDetail && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4">
          <div className="w-full max-w-2xl rounded-lg bg-white p-6 shadow-xl max-h-[85vh] overflow-y-auto">
            <div className="flex items-center justify-between border-b border-divider pb-3">
              <div>
                <h3 className="text-base font-semibold text-ink">
                  Chi tiết gợi ý AI · #{selectedHistoryDetail.id}
                </h3>
                <p className="text-xs text-muted">
                  Tạo lúc {formatDate(selectedHistoryDetail.created_at)}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedHistoryDetail(null)}
                className="p-1 text-muted hover:text-ink rounded"
              >
                <X size={18} />
              </button>
            </div>

            <div className="mt-4 space-y-3">
              <h4 className="text-xs font-semibold uppercase tracking-wider text-muted">
                Danh sách sản phẩm được AI xếp hạng:
              </h4>
              {(selectedHistoryDetail.items || []).map((item, idx) => (
                <div key={item.item_id || idx} className="rounded-md border border-line p-3">
                  <div>
                    <p className="text-xs font-semibold text-ink">
                      Top {item.rank || idx + 1}: {item.name}
                    </p>
                    <p className="text-[11px] text-muted">
                      {item.category} · {item.source} · {item.price == null ? "Chưa có giá" : formatPrice(item.price)}
                    </p>
                    {item.reason && (
                      <p className="mt-1 text-xs text-primary leading-relaxed">
                        💡 {item.reason}
                      </p>
                    )}
                  </div>
                  {item.source !== "csv" && item.product_url && (
                    <a
                      href={item.product_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="shrink-0 text-xs text-primary hover:underline flex items-center gap-1"
                    >
                      Mở link <ExternalLink size={12} />
                    </a>
                  )}
                  <RecommendationFeedback runId={selectedHistoryDetail.run_id} itemId={item.item_id} productName={item.name} />
                </div>
              ))}
            </div>

            <div className="mt-5 text-right">
              <Button size="sm" onClick={() => setSelectedHistoryDetail(null)}>
                Đóng
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
