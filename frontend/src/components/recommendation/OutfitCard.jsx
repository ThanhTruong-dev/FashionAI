import { useEffect, useState } from "react";
import RecommendationFeedback from "./RecommendationFeedback";
import { Bookmark, BookmarkCheck, Box, ExternalLink, Sparkles } from "lucide-react";
import Badge from "../common/Badge";
import Button from "../common/Button";
import formatPrice from "../../utils/formatPrice";
import { saveOutfit, deleteSavedOutfit } from "../../services/savedOutfitService";
import { recordRecommendationEvent } from "../../services/feedbackService";
import { trackCampaignClick, trackCampaignImpression } from "../../services/campaignService";
import { normalizeAppAssetUrl } from "../../services/communityService";

export default function OutfitCard({ outfit, budgetMax, onTryOn2D, onTryOn3D }) {
  const [savedId, setSavedId] = useState(null);
  const [saved, setSaved] = useState(false);
  const [savingOutfit, setSavingOutfit] = useState(false);
  const [saveError, setSaveError] = useState("");
  const [saveSuccess, setSaveSuccess] = useState("");

  const primaryProduct = outfit.items?.[0];
  const primaryProductId = Number(primaryProduct?.productId);
  const effectiveCampaignId = primaryProduct?.campaignId || outfit.campaignId || null;

  useEffect(() => {
    if (outfit.isSponsored && effectiveCampaignId && Number.isInteger(primaryProductId) && primaryProductId > 0) {
      trackCampaignImpression(effectiveCampaignId, primaryProductId).catch(() => {});
    }
  }, [effectiveCampaignId, outfit.isSponsored, primaryProductId]);

  const [failedImageSrc, setFailedImageSrc] = useState(null);

  const total = (outfit.items || []).reduce((sum, item) => sum + (Number(item.price) || 0), 0);
  const overBudget = outfit.alternative?.newTotal && budgetMax
    ? Math.max(0, outfit.alternative.newTotal - budgetMax)
    : 0;

  const image = normalizeAppAssetUrl(
    outfit.image || outfit.image_url || outfit.items?.[0]?.imageUrl || outfit.items?.[0]?.image_url || null,
  );
  const imageUnavailable = Boolean(image && failedImageSrc === image);

  // Xử lý Lưu Outfit vào SQL Server qua Backend API
  async function handleToggleSave() {
    if (saved) {
      if (savingOutfit) return;
      setSavingOutfit(true);
      try { if (savedId) await deleteSavedOutfit(savedId); setSaved(false); setSavedId(null); setSaveSuccess("Đã bỏ lưu trên máy chủ."); }
      catch (failure) { setSaveError(failure.message); }
      finally { setSavingOutfit(false); }
      return;
    }

    setSavingOutfit(true);
    setSaveError("");
    setSaveSuccess("");

    try {
      const stored = await saveOutfit({
        name: outfit.title,
        notes: outfit.reasons?.[0] || "",
        runId: outfit.runId,
        items: outfit.items,
      });

      setSavedId(stored.id);
      // Ghi nhận sự kiện telemetry lưu outfit
      if (outfit.runId) {
        recordRecommendationEvent({
          runId: outfit.runId,
          itemId: outfit.items?.[0]?.recommendationItemId,
          eventType: "save",
        });
      }

      setSaved(true);
      setSaveSuccess("Đã lưu vào danh sách yêu thích!");
    } catch (err) {
      setSaveError(err.message || "Không thể lưu outfit.");
    } finally {
      setSavingOutfit(false);
    }
  }

  function handleProductClick() {
    const product = outfit.items?.[0];
    const numericProductId = Number(product?.productId);
    if (Number.isInteger(numericProductId) && numericProductId > 0) {
      trackCampaignClick(product.campaignId || outfit.campaignId || null, numericProductId).catch((error) =>
        console.error("Campaign click tracking failed.", error),
      );
    }
    if (outfit.runId && !product?.campaignId) {
      recordRecommendationEvent({
        runId: outfit.runId,
        itemId: product?.recommendationItemId,
        eventType: "click",
      });
    }
  }

  return (
    <article className="flex h-full min-w-0 flex-col rounded-lg border border-line bg-white p-5 shadow-sm transition hover:shadow-md">
      <div className="mb-4 flex items-center justify-between gap-3">
        <Badge variant="primary">
          TOP {String(outfit.rank).padStart(2, "0")}
        </Badge>
        {outfit.isSponsored ? (
          <Badge>Tài trợ</Badge>
        ) : (
          <span className="text-xs text-muted">Không tài trợ</span>
        )}
      </div>

      {image && !imageUnavailable ? (
        <img
          src={image}
          onError={() => setFailedImageSrc(image)}
          alt={outfit.title}
          className="aspect-3/4 w-full rounded-md bg-primary-soft object-cover"
          loading="lazy"
        />
      ) : (
        <div
          className="grid aspect-3/4 place-items-center rounded-md bg-primary-soft p-5 text-center text-sm text-muted"
          role="img"
          aria-label={outfit.title}
        >
          Sản phẩm chưa có ảnh từ dữ liệu catalog
        </div>
      )}

      <h2 className="mt-5 text-lg font-semibold text-ink">{outfit.title}</h2>
      {outfit.items?.some((item) => item.isHotProduct) && <Badge variant="success" className="mt-2 w-fit">🔥 Xu hướng</Badge>}

      <ul className="mt-4 space-y-4">
        {outfit.items.map((item, idx) => (
          <li key={item.id || idx}>
            <p className="text-sm font-medium">
              {item.name} · {item.price == null ? "Chưa có giá" : formatPrice(item.price)}
            </p>
            <div className="mt-1 flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs text-muted">{item.source}</span>
              {item.shopUrl && item.isPurchasable !== false && <a
                href={item.shopUrl}
                target="_blank"
                rel="noopener noreferrer"
                onClick={handleProductClick}
                className="text-xs text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary"
              >
                Mở cửa hàng ↗
              </a>}
            </div>
          </li>
        ))}
      </ul>

      <div className="mt-5 flex items-center justify-between gap-2 border-t border-divider pt-3">
        <span className="text-sm text-muted">Tổng outfit</span>
        <strong className="text-lg text-primary">{outfit.items.every((item) => item.price == null) ? "Chưa có giá" : formatPrice(total)}</strong>
      </div>

      {outfit.reasons?.length > 0 && (
        <div className="mt-4 border-t border-divider pt-4">
          <h3 className="mb-2 text-sm font-semibold text-ink">Vì sao phù hợp với bạn?</h3>
          <div className="space-y-2">
            {outfit.reasons.map((reason, idx) => (
              <p className="text-xs leading-relaxed text-muted" key={idx}>
                {reason}
              </p>
            ))}
          </div>
        </div>
      )}

      {outfit.alternative?.text && (
        <div className="my-4 border-t border-divider pt-3">
          <h3 className="mb-1 text-sm font-semibold text-ink">Lựa chọn thay thế</h3>
          <p className="text-xs leading-relaxed text-muted">
            {outfit.alternative.text}
          </p>
          {outfit.alternative.newTotal && (
            <p className="mt-1.5 text-sm font-medium text-primary">
              → {formatPrice(outfit.alternative.newTotal)}{" "}
              {overBudget > 0 && (
                <span className="text-xs text-warning">
                  (vượt {formatPrice(overBudget)})
                </span>
              )}
            </p>
          )}
        </div>
      )}

      {saveSuccess && (
        <p className="mt-2 text-xs text-success" role="status">
          ✓ {saveSuccess}
        </p>
      )}
      {saveError && (
        <p className="mt-2 text-xs text-danger" role="alert">
          {saveError}
        </p>
      )}

      <div className="mt-auto flex flex-wrap gap-2 pt-4">
        {onTryOn2D && (
          <Button
            variant="outline"
            size="sm"
            className="border-primary bg-primary-soft/50 text-primary hover:bg-primary-soft"
            icon={<Sparkles size={15} aria-hidden="true" />}
            onClick={() => onTryOn2D({ ...outfit, image: imageUnavailable ? null : image })}
          >
            Mặc thử 2D
          </Button>
        )}
        {onTryOn3D && (
          <Button
            variant="outline"
            size="sm"
            className="border-primary/40 text-primary hover:bg-primary/5"
            icon={<Box size={15} aria-hidden="true" />}
            onClick={() => onTryOn3D({ ...outfit, image: imageUnavailable ? null : image })}
          >
            Xem 3D 360°
          </Button>
        )}
        <Button
          variant="outline"
          size="sm"
          loading={savingOutfit}
          icon={
            saved ? (
              <BookmarkCheck size={15} aria-hidden="true" />
            ) : (
              <Bookmark size={15} aria-hidden="true" />
            )
          }
          onClick={handleToggleSave}
          aria-pressed={saved}
        >
          {saved ? "Đã lưu outfit" : "Lưu outfit"}
        </Button>
        {outfit.items?.[0]?.shopUrl && outfit.items?.[0]?.isPurchasable !== false ? <a
          href={outfit.items?.[0]?.shopUrl || undefined}
          aria-disabled={!outfit.items?.[0]?.shopUrl}
          target="_blank"
          rel="noopener noreferrer"
          onClick={handleProductClick}
          className="inline-flex items-center justify-center gap-2 rounded-md border border-primary bg-primary px-3 py-2 text-xs font-medium text-white transition hover:opacity-90 focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-4"
        >
          Xem sản phẩm <ExternalLink size={14} aria-hidden="true" />
        </a> : <p className="text-xs text-muted">Catalog tham khảo · chưa có mặt hàng để mua.</p>}
      </div>
      <RecommendationFeedback runId={outfit.runId} itemId={outfit.items?.[0]?.recommendationItemId} productName={outfit.title} />
    </article>
  );
}
