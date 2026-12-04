import { useEffect, useRef, useState } from "react";
import { useLocation } from "react-router-dom";
import { Sparkles } from "lucide-react";
import { getFashionProfile } from "../../services/recommendService";
import { useAiQuota } from "../../contexts/AiQuotaContext";
import Card from "../../components/common/Card";
import Button from "../../components/common/Button";
import ImageUploadBox from "../../components/recommendation/ImageUploadBox";
import BodyMeasurementsBox from "../../components/recommendation/BodyMeasurementsBox";
import PreferenceForm from "../../components/recommendation/PreferenceForm";
import AiQuotaBox from "../../components/recommendation/AiQuotaBox";
import LoadingAnalysis from "../../components/recommendation/LoadingAnalysis";
import useGenerateRecommendations from "../../components/recommendation/useGenerateRecommendations";
import useActiveMasterData from "../../hooks/useActiveMasterData";
import { isRealApi } from "../../config/features";
import { styles, occasions } from "../../mocks/recommend";
import { formatStyleLabel, formatOccasionLabel } from "../../utils/fashionLabels";

function selectedValue(options, value) {
  return options.find((option) => option.value.toLowerCase() === value?.toLowerCase())?.value || "";
}

export default function AIStylist() {
  const location = useLocation();
  const criteria = location.state?.criteria;
  const [values, setValues] = useState(() => ({
    occasion: criteria?.occasion || "",
    style: criteria?.style || "",
    budgetMin: criteria?.budgetMin ?? 500000,
    budgetMax: criteria?.budgetMax ?? 1200000,
    topN: criteria?.topN ?? 3,
  }));
  const [image, setImage] = useState(criteria?.image || null);
  const [isPrivate, setIsPrivate] = useState(criteria?.isPrivate ?? true);
  const [imageInvalid, setImageInvalid] = useState(false);
  const [bust, setBust] = useState(criteria?.bust ? String(criteria.bust) : "");
  const [waist, setWaist] = useState(criteria?.waist ? String(criteria.waist) : "");
  const [hip, setHip] = useState(criteria?.hip ? String(criteria.hip) : "");
  const [profile, setProfile] = useState(null);
  const [profileError, setProfileError] = useState("");
  const editedFieldsRef = useRef(new Set());
  const { quota } = useAiQuota();
  const { generate, loading, error } = useGenerateRecommendations();
  const realAccount = isRealApi("ACCOUNT_API");
  const styleData = useActiveMasterData("StyleTag", realAccount);
  const occasionData = useActiveMasterData("Occasion", realAccount);
  const styleOptions = realAccount
    ? (styleData.options ?? []).map(({ displayName }) => ({ value: displayName, label: formatStyleLabel(displayName) }))
    : styles.map((value) => ({ value, label: formatStyleLabel(value) }));
  const occasionOptions = realAccount
    ? (occasionData.options ?? []).map(({ code, displayName }) => ({ value: code, label: displayName }))
    : occasions.map((value) => ({ value, label: formatOccasionLabel(value) }));
  const resolvedValues = {
    ...values,
    style: styleData.options ? selectedValue(styleOptions, values.style) : values.style,
    occasion: occasionData.options ? selectedValue(occasionOptions, values.occasion) : values.occasion,
  };

  useEffect(() => {
    let active = true;
    getFashionProfile()
      .then((data) => {
        if (active) {
          const hasProfileBudget = Number(data.budgetMax) > 0;
          setProfile(data);
          setValues((current) => ({
            ...current,
            occasion: editedFieldsRef.current.has("occasion")
              ? current.occasion
              : criteria?.occasion || data.occasions?.[0] || current.occasion,
            style: editedFieldsRef.current.has("style")
              ? current.style
              : criteria?.style || data.styles?.[0] || data.style || current.style,
            budgetMin: editedFieldsRef.current.has("budgetMin")
              ? current.budgetMin
              : criteria?.budgetMin ?? (hasProfileBudget && Number.isFinite(Number(data.budgetMin)) ? Number(data.budgetMin) : current.budgetMin),
            budgetMax: editedFieldsRef.current.has("budgetMax")
              ? current.budgetMax
              : criteria?.budgetMax ?? (hasProfileBudget ? Number(data.budgetMax) : current.budgetMax),
          }));
        }
      })
      .catch(() => {
        if (active)
          setProfileError(
            "Không tải được hồ sơ thời trang. Vui lòng tải lại trang.",
          );
      });
    return () => {
      active = false;
    };
  }, [criteria?.budgetMax, criteria?.budgetMin, criteria?.occasion, criteria?.style]);

  const errors = {};
  if (
    values.budgetMin === "" ||
    !Number.isFinite(values.budgetMin) ||
    values.budgetMin < 0
  )
    errors.budgetMin = "Vui lòng nhập ngân sách hợp lệ.";
  if (
    values.budgetMax === "" ||
    !Number.isFinite(values.budgetMax) ||
    values.budgetMax <= 0
  )
    errors.budgetMax = "Ngân sách tối đa phải lớn hơn 0.";
  if (
    !errors.budgetMin &&
    !errors.budgetMax &&
    values.budgetMin > values.budgetMax
  )
    errors.budgetMax = "Ngân sách đến phải lớn hơn hoặc bằng ngân sách từ.";

  // Kiểm tra tính hợp lệ của số đo 3 vòng (nếu người dùng có nhập)
  let measurementsError = "";
  const hasAnyMeas = Boolean(bust || waist || hip);
  const hasAllMeas = Boolean(bust && waist && hip);
  if (hasAnyMeas && !hasAllMeas) {
    measurementsError = "Vui lòng nhập đầy đủ cả 3 vòng (Ngực, Eo, Hông) hoặc xóa trống cả 3.";
  } else if (hasAllMeas) {
    const b = parseFloat(bust);
    const w = parseFloat(waist);
    const h = parseFloat(hip);
    if (isNaN(b) || isNaN(w) || isNaN(h)) {
      measurementsError = "Số đo các vòng phải là số hợp lệ.";
    } else if (b < 40 || b > 180 || w < 40 || w > 180 || h < 40 || h > 180) {
      measurementsError = "Số đo từng vòng nên nằm trong khoảng thực tế từ 40cm đến 180cm.";
    }
  }

  const invalid = Object.keys(errors).length > 0 || imageInvalid || Boolean(measurementsError);

  function clearMeasurements() {
    setBust("");
    setWaist("");
    setHip("");
  }

  function submit(event) {
    event.preventDefault();
    if (invalid || !profile || quota <= 0 || loading) return;

    const payload = {
      ...resolvedValues,
      image,
      isPrivate,
      bust: hasAllMeas ? Number(bust) : null,
      waist: hasAllMeas ? Number(waist) : null,
      hip: hasAllMeas ? Number(hip) : null,
    };

    generate(payload);
  }

  return (
    <div className="mx-auto w-full max-w-6xl px-5 py-10 sm:px-8 lg:py-12">
      <div className="mb-7">
        <p className="mb-3 text-xs font-semibold tracking-wide text-primary">
          TƯ VẤN PHONG CÁCH CÁ NHÂN
        </p>
        <h1 className="font-serif text-3xl leading-tight font-bold sm:text-4xl">
          Hôm nay, bạn muốn mặc gì?
        </h1>
        <p className="mt-3 text-sm text-muted">
          Từ hồ sơ của bạn đến những outfit phù hợp — có giải thích, có lựa
          chọn.
        </p>
      </div>
      <form
        onSubmit={submit}
        className="grid items-start gap-6 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]"
        aria-busy={loading}
      >
        <div className="min-w-0 space-y-5">
          <ImageUploadBox
            image={image}
            onChange={setImage}
            isPrivate={isPrivate}
            onPrivacyChange={setIsPrivate}
            onValidationChange={setImageInvalid}
            disabled={loading}
          />
          <BodyMeasurementsBox
            bust={bust}
            waist={waist}
            hip={hip}
            onChangeBust={setBust}
            onChangeWaist={setWaist}
            onChangeHip={setHip}
            onClear={clearMeasurements}
            error={measurementsError}
            disabled={loading}
          />
          <Card className="flex items-start gap-3">
            <Sparkles
              size={18}
              className="shrink-0 text-primary"
              aria-hidden="true"
            />
            <div>
              <h2 className="text-sm font-semibold">
                Gợi ý cụ thể, không chỉ một bức ảnh đẹp
              </h2>
              <p className="mt-2 text-xs leading-relaxed text-muted">
                Mỗi outfit gồm sản phẩm, giá tham khảo và lý do phù hợp với tỷ
                lệ cơ thể, gu thẩm mỹ, dịp sử dụng và ngân sách.
              </p>
            </div>
          </Card>
        </div>
        <Card>
          <PreferenceForm
            profile={profile}
            values={resolvedValues}
            styleOptions={styleOptions}
            occasionOptions={occasionOptions}
            onChange={(key, value) => {
              editedFieldsRef.current.add(key);
              setValues((previous) => ({ ...previous, [key]: value }));
            }}
            errors={errors}
            disabled={loading}
          />
          <AiQuotaBox topN={values.topN} />
          {(error || profileError || styleData.error || occasionData.error) && (
            <p className="mb-4 text-xs text-danger" role="alert">
              {error || profileError || styleData.error || occasionData.error}
            </p>
          )}
          {quota === 0 && (
            <p className="mb-4 text-xs text-danger" role="status">
              Bạn đã hết lượt AI.
            </p>
          )}
          <Button
            type="submit"
            fullWidth
            loading={loading}
            disabled={quota === 0 || invalid || !profile}
            icon={<Sparkles size={16} aria-hidden="true" />}
          >
            Tạo đề xuất · Dùng 1 lượt AI
          </Button>
          <p className="mt-4 text-xs leading-relaxed text-muted">
            Giá và tồn kho có thể thay đổi tại Shopee/Lazada. Gợi ý AI mang tính
            tham khảo.
          </p>
        </Card>
      </form>
      {loading && <LoadingAnalysis />}
    </div>
  );
}
