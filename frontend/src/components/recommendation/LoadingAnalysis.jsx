import { useEffect, useState } from "react";
import { Sparkles } from "lucide-react";

const steps = [
  "Đang phân tích hồ sơ...",
  "Đang tìm sản phẩm phù hợp...",
  "Đang phối outfit...",
];
export default function LoadingAnalysis() {
  const [step, setStep] = useState(0);
  useEffect(() => {
    const timer = setInterval(
      () => setStep((previous) => Math.min(previous + 1, steps.length - 1)),
      500,
    );
    return () => clearInterval(timer);
  }, []);
  return (
    <div
      className="fixed inset-0 z-50 grid place-items-center bg-ink/35 p-5"
      role="status"
      aria-live="polite"
    >
      <div className="w-full max-w-sm rounded-xl border border-line bg-white p-8 text-center shadow-xl">
        <Sparkles
          className="mx-auto mb-4 animate-pulse text-primary"
          size={30}
          aria-hidden="true"
        />
        <p className="text-base font-medium text-ink">{steps[step]}</p>
        <p className="mt-3 text-xs text-muted">
          Đang chuẩn bị gợi ý riêng cho bạn.
        </p>
      </div>
    </div>
  );
}
