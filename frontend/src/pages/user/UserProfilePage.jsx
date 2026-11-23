import { isRealApi } from "../../config/features";
import RecommendationFeedback from "../../components/recommendation/RecommendationFeedback";
import { listProducts } from "../../services/products";
import {
  getAccount,
  accountView,
  getFashionAccount,
  fashionView,
  getSecurity,
  getSessions,
  changeEmail,
  changePassword,
  uploadAvatar,
  logoutOtherSessions,
  requestExport,
  requestDeletion,
} from "../../services/accountService";
import {
  getPosts,
  getSavedPosts,
  setSave,
  postView,
  getFollowers,
  getFollowing,
  normalizeImageUrl,
  emptyImage,
  getNumericAccountId,
  isCurrentUserId,
} from "../../services/communityService";
import { errorMessage } from "../../services/apiErrors";
import ProfileDialog from "../../components/profile/ProfileDialog";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  Camera,
  Check,
  CheckCircle2,
  Download,
  Edit2,
  ExternalLink,
  Eye,
  Grid,
  Heart,
  History,
  LockKeyhole,
  LogOut,
  RefreshCw,
  ShieldCheck,
  Store,
  Trash2,
  UserRound,
  X,
  Bookmark,
  BookmarkCheck,
} from "lucide-react";
import { useAuth } from "../../hooks/useAuth";
import Badge from "../../components/common/Badge";
import Button from "../../components/common/Button";
import Card from "../../components/common/Card";
import Input from "../../components/common/Input";
import {
  mockFashionProfile,
  occasions as mockFashionOccasions,
  styles as mockFashionStyles,
} from "../../mocks/recommend";
import formatHeight from "../../utils/formatHeight";
import formatPrice from "../../utils/formatPrice";
import { formatOccasionLabel, formatStyleLabel } from "../../utils/fashionLabels";
import fashionHero from "../../assets/images/hero.png";
import {
  getSavedOutfits,
  updateSavedOutfit,
  deleteSavedOutfit,
} from "../../services/savedOutfitService";
import {
  getRecommendationHistory,
  getRecommendationHistoryDetail,
} from "../../services/historyService";

const fashionStyles = isRealApi("ACCOUNT_API")
  ? ["Minimalist", "Smart Casual", "Streetwear", "Vintage", "Feminine", "Sporty", "Classic"]
  : mockFashionStyles;
const fashionOccasions = isRealApi("ACCOUNT_API")
  ? ["Work", "Casual", "Event", "Travel"]
  : mockFashionOccasions;
const emptyFashion = { height: "", weight: "", styles: [], occasions: [], budgetMin: 0, budgetMax: 0, style: "" };

const profileTabs = [
  { id: "posts", label: "Bài đăng", icon: Grid },
  { id: "saved-posts", label: "Bài viết đã lưu", icon: BookmarkCheck },
  { id: "saved-outfits", label: "Outfit đã lưu", icon: Bookmark },
  { id: "history", label: "Lịch sử AI", icon: History },
  { id: "style", label: "Gu thời trang", icon: SparkleIcon },
  { id: "personal", label: "Chỉnh sửa hồ sơ", icon: Edit2 },
  { id: "privacy", label: "Cài đặt & Bảo mật", icon: ShieldCheck },
];

function SparkleIcon(props) {
  return (
    <span {...props} className="inline-block text-xs font-bold leading-none">
      ✦
    </span>
  );
}

const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function formatDate(value) {
  if (!value) return "Chưa ghi nhận";
  try {
    const d = new Date(value);
    if (!isNaN(d.getTime())) {
      return new Intl.DateTimeFormat("vi-VN", {
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      }).format(d);
    }
  } catch {}
  return value;
}

function getProfile(session) {
  if (!session) return { name: "", username: "", bio: "", email: "", avatar: "", publicProfile: true, weeklyStyleEmail: false };
  return {
    name: session.name || "",
    username: session.username || "",
    bio: session.bio || "",
    email: session.email || "",
    avatar: session.avatar ? normalizeImageUrl(session.avatar) : "",
    publicProfile: session.publicProfile ?? true,
    weeklyStyleEmail: Boolean(session.weeklyStyleEmail),
  };
}

function getFashionProfile(session) {
  if (!session) return { ...emptyFashion };
  const stored = session?.fashionProfile || (isRealApi("ACCOUNT_API") ? emptyFashion : mockFashionProfile);
  const stylesList = Array.isArray(stored?.styles)
    ? stored.styles
    : typeof stored?.styles === "string"
      ? stored.styles.split(",").map((s) => s.trim()).filter(Boolean)
      : stored?.style ? [stored.style] : [];
  const occasionsList = Array.isArray(stored?.occasions)
    ? stored.occasions
    : typeof stored?.occasions === "string"
      ? stored.occasions.split(",").map((s) => s.trim()).filter(Boolean)
      : [];
  return {
    ...(isRealApi("ACCOUNT_API") ? emptyFashion : mockFashionProfile),
    ...(stored || {}),
    styles: stylesList,
    occasions: occasionsList,
  };
}

export default function UserProfilePage() {
  const { session, updateProfile, acceptAccount, logout } = useAuth();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const fileRef = useRef(null);
  const [avatarPreviewOpen, setAvatarPreviewOpen] = useState(false);
  const [draft, setDraft] = useState(() => (session ? getProfile(session) : null));
  const [fashionDraft, setFashionDraft] = useState(() => (session ? getFashionProfile(session) : null));
  const isMerchant = Boolean(session && String(session.role || "").toLowerCase() === "merchant");
  const visibleTabs = useMemo(
    () => (isMerchant
      ? [profileTabs[0], { id: "shop-products", label: "Sản phẩm của shop", icon: Store }, ...profileTabs.slice(1)]
      : profileTabs),
    [isMerchant],
  );
  const requestedTab = visibleTabs.some((tab) => tab.id === searchParams.get("tab"))
    ? searchParams.get("tab")
    : null;
  const [localActiveTab, setLocalActiveTab] = useState(requestedTab || "posts");
  const activeTab = requestedTab || localActiveTab;
  const setActiveTab = (tab) => {
    setLocalActiveTab(tab);
    if (searchParams.has("tab")) {
      const nextParams = new URLSearchParams(searchParams);
      nextParams.delete("tab");
      setSearchParams(nextParams, { replace: true });
    }
  };
  const [modal, setModal] = useState("");
  const [modalValues, setModalValues] = useState({ email: "", currentPassword: "", newPassword: "", confirmPassword: "" });
  const [modalError, setModalError] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  const [readingAvatar, setReadingAvatar] = useState(false);
  const [focusedBudgetField, setFocusedBudgetField] = useState(null);

  // Followers & Following state
  const [followers, setFollowers] = useState([]);
  const [following, setFollowing] = useState([]);
  const [userPosts, setUserPosts] = useState([]);
  const [followModal, setFollowModal] = useState(null); // 'followers' | 'following' | null

  // Merchant products state (only used when isMerchant)
  const [shopProducts, setShopProducts] = useState([]);
  const [loadingShopProducts, setLoadingShopProducts] = useState(false);
  const [shopProductsError, setShopProductsError] = useState("");

  // Saved Posts state
  const [savedPosts, setSavedPosts] = useState([]);
  const [loadingSavedPosts, setLoadingSavedPosts] = useState(false);
  const [savedPostsError, setSavedPostsError] = useState("");

  // Saved Outfits state
  const [savedOutfits, setSavedOutfits] = useState([]);
  const [loadingSavedOutfits, setLoadingSavedOutfits] = useState(false);
  const [savedOutfitsError, setSavedOutfitsError] = useState("");
  const [renamingOutfitId, setRenamingOutfitId] = useState(null);
  const [renameText, setRenameText] = useState("");
  const [savingRename, setSavingRename] = useState(false);

  // AI History state
  const [historyItems, setHistoryItems] = useState([]);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const [historyError, setHistoryError] = useState("");
  const [selectedHistoryDetail, setSelectedHistoryDetail] = useState(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  const [security, setSecurity] = useState(null);
  const [sessions, setSessions] = useState([]);
  const [accountLoading, setAccountLoading] = useState(isRealApi("ACCOUNT_API"));

  useEffect(() => {
    if (!avatarPreviewOpen) return undefined;

    function handleKeyDown(event) {
      if (event.key === "Escape") setAvatarPreviewOpen(false);
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [avatarPreviewOpen]);

  const sessionUserId = session?.id;
  const sessionAccountId = session?.accountId;

  useEffect(() => {
    if (!sessionUserId) return;
    let active = true;

    const loadSocialAndPosts = (targetAccountId) => {
      const numericId = getNumericAccountId({ accountId: targetAccountId });
      if (numericId !== null) {
        getFollowers(numericId)
          .then((data) => { if (active && Array.isArray(data)) setFollowers(data); })
          .catch(() => {});

        getFollowing(numericId)
          .then((data) => { if (active && Array.isArray(data)) setFollowing(data); })
          .catch(() => {});

        getPosts(1, numericId)
          .then((res) => {
            if (!active) return;
            const myPosts = (res.items || []).filter((p) =>
              isCurrentUserId({ id: sessionUserId, accountId: numericId }, p.authorId),
            );
            setUserPosts(myPosts.map(postView));
          })
          .catch(() => {});
      } else if (!isRealApi("ACCOUNT_API")) {
        getPosts()
          .then((res) => {
            if (!active) return;
            const myPosts = (res.items || []).filter((p) =>
              isCurrentUserId({ id: sessionUserId, accountId: sessionAccountId }, p.authorId),
            );
            setUserPosts(myPosts.map(postView));
          })
          .catch(() => {});
      }
    };

    const initialAccountId = getNumericAccountId({ accountId: sessionAccountId });
    if (initialAccountId !== null || !isRealApi("ACCOUNT_API")) {
      loadSocialAndPosts(initialAccountId);
    }

    // Load saved posts count
    getSavedPosts(1)
      .then((res) => {
        if (!active) return;
        setSavedPosts((res.items || []).map(postView));
      })
      .catch(() => {});

    if (isRealApi("ACCOUNT_API")) {
      Promise.allSettled([getAccount(), getFashionAccount(), getSecurity(), getSessions()]).then((results) => {
        if (!active) return;
        const [account, fashion, secure, devices] = results;
        if (account.status === "fulfilled") {
          const view = accountView(account.value);
          acceptAccount(view);
          setDraft(getProfile(view));
          if (initialAccountId === null && view.accountId) {
            loadSocialAndPosts(view.accountId);
          }
        }
        if (fashion.status === "fulfilled" && fashion.value) setFashionDraft(fashionView(fashion.value));
        if (secure.status === "fulfilled") setSecurity(secure.value);
        if (devices.status === "fulfilled") setSessions(devices.value);
        const failed = results.find(
          (result, i) => result.status === "rejected" && !(i === 1 && result.reason.response?.status === 404)
        );
        if (failed) setError(errorMessage(failed.reason));
        setAccountLoading(false);
      });
    }

    return () => { active = false; };
  }, [sessionUserId, sessionAccountId, acceptAccount]);

  const dirty = useMemo(() => {
    if (!session || !draft) return false;
    return Object.keys(draft).some((key) => draft[key] !== (getProfile(session)[key] ?? ""));
  }, [draft, session]);

  const fashionDirty = useMemo(() => {
    if (!session || !fashionDraft) return false;
    return JSON.stringify(fashionDraft) !== JSON.stringify(getFashionProfile(session));
  }, [fashionDraft, session]);

  async function loadSavedOutfits() {
    setLoadingSavedOutfits(true);
    setSavedOutfitsError("");
    try {
      const data = await getSavedOutfits();
      setSavedOutfits(data.items || []);
    } catch (err) {
      setSavedOutfitsError(err.response?.data?.detail || err.message || "Không thể tải danh sách outfit đã lưu.");
    } finally {
      setLoadingSavedOutfits(false);
    }
  }

  async function loadHistory() {
    setLoadingHistory(true);
    setHistoryError("");
    try {
      const data = await getRecommendationHistory();
      setHistoryItems(data.items || []);
    } catch (err) {
      setHistoryError(err.response?.data?.detail || err.message || "Không thể tải lịch sử gợi ý AI.");
    } finally {
      setLoadingHistory(false);
    }
  }

  async function handleViewHistoryDetail(id) {
    setLoadingDetail(true);
    try {
      const detail = await getRecommendationHistoryDetail(id);
      setSelectedHistoryDetail(detail);
    } catch (err) {
      setError(err.response?.data?.detail || err.message || "Không thể tải chi tiết lịch sử.");
    } finally {
      setLoadingDetail(false);
    }
  }

  async function handleRenameSubmit(id) {
    if (!renameText.trim()) return;
    setSavingRename(true);
    try {
      await updateSavedOutfit(id, { name: renameText.trim() });
      setSavedOutfits((prev) =>
        prev.map((o) => (o.id === id ? { ...o, name: renameText.trim() } : o))
      );
      setRenamingOutfitId(null);
      setRenameText("");
      setMessage("Đã đổi tên outfit thành công.");
    } catch (err) {
      setError(err.response?.data?.detail || err.message || "Đổi tên thất bại.");
    } finally {
      setSavingRename(false);
    }
  }

  async function handleDeleteSavedOutfit(id) {
    if (!window.confirm("Bạn có chắc chắn muốn xóa outfit này khỏi danh sách đã lưu?")) return;
    try {
      await deleteSavedOutfit(id);
      setSavedOutfits((prev) => prev.filter((o) => o.id !== id));
      setMessage("Đã xóa outfit thành công.");
    } catch (err) {
      setError(err.response?.data?.detail || err.message || "Xóa outfit thất bại.");
    }
  }

  async function loadSavedPosts() {
    setLoadingSavedPosts(true);
    setSavedPostsError("");
    try {
      const data = await getSavedPosts(1);
      setSavedPosts((data.items || []).map(postView));
    } catch (err) {
      setSavedPostsError(err.response?.data?.detail || err.message || "Không thể tải danh sách bài viết đã lưu.");
    } finally {
      setLoadingSavedPosts(false);
    }
  }

  async function handleUnsavePost(e, postId) {
    e.preventDefault();
    e.stopPropagation();
    try {
      await setSave(postId, false);
      setSavedPosts((prev) => prev.filter((p) => String(p.id) !== String(postId)));
      setMessage("Đã bỏ lưu bài viết thành công.");
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  useEffect(() => {
    if (!isMerchant) return undefined;
    const controller = new AbortController();
    // oxlint-disable-next-line react/set-state-in-effect
    setLoadingShopProducts(true);
    setShopProductsError("");
    listProducts(controller.signal)
      .then((data) => {
        if (controller.signal.aborted) return;
        const items = Array.isArray(data) ? data : (data?.items || data?.products || []);
        setShopProducts(items);
      })
      .catch((err) => {
        if (!controller.signal.aborted) {
          setShopProductsError(errorMessage(err) || "Không thể tải sản phẩm của cửa hàng.");
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadingShopProducts(false);
      });
    return () => controller.abort();
  }, [isMerchant]);

  useEffect(() => {
    if (activeTab === "saved-posts") {
      loadSavedPosts();
    } else if (activeTab === "saved-outfits") {
      loadSavedOutfits();
    } else if (activeTab === "history") {
      loadHistory();
    }
  }, [activeTab]);

  if (!session || !draft) return <Navigate to="/login" replace />;

  function setField(name, value) {
    setDraft((current) => ({ ...current, [name]: value }));
    setMessage("");
    setError("");
  }

  async function saveProfile(event) {
    event?.preventDefault();
    if (saving) return;
    if (!draft.name.trim()) {
      setError("Tên hiển thị không được để trống.");
      return;
    }
    if (!/^[\p{L}\p{N}_.]{3,24}$/u.test(draft.username.trim())) {
      setError("Tên người dùng cần từ 3–24 ký tự chữ, số, dấu chấm hoặc gạch dưới.");
      return;
    }
    if (!emailPattern.test(draft.email.trim())) {
      setError("Email không đúng định dạng.");
      return;
    }
    setSaving(true);
    if (isRealApi("ACCOUNT_API")) {
      if (draft.email.trim() !== session.email) {
        setSaving(false);
        setError("Hãy dùng mục Thay đổi email để xác thực mật khẩu.");
        return;
      }
      try {
        await updateProfile(draft);
        setMessage("Thông tin đã lưu trên máy chủ.");
        setError("");
      } catch (failure) {
        setError(errorMessage(failure));
      } finally {
        setSaving(false);
      }
      return;
    }
    window.setTimeout(() => {
      const changedEmail = draft.email.trim() !== session.email;
      updateProfile({
        name: draft.name.trim(),
        username: draft.username.trim(),
        bio: draft.bio,
        email: draft.email.trim(),
        emailVerified: changedEmail ? false : session.emailVerified,
        avatar: draft.avatar,
        publicProfile: draft.publicProfile,
        weeklyStyleEmail: draft.weeklyStyleEmail,
      });
      setDraft((current) => ({
        ...current,
        name: current.name.trim(),
        username: current.username.trim(),
        email: current.email.trim(),
      }));
      setMessage(
        changedEmail
          ? "Thông tin đã lưu. Email mới chưa được xác minh."
          : "Thông tin cá nhân đã được lưu thành công."
      );
      setError("");
      setSaving(false);
    }, 300);
  }

  function setFashionField(name, value) {
    setFashionDraft((current) => ({ ...current, [name]: value }));
    setMessage("");
    setError("");
  }

  function toggleFashionStyle(style) {
    if (fashionDraft.styles.includes(style)) {
      setFashionField("styles", fashionDraft.styles.filter((item) => item !== style));
    } else if (fashionDraft.styles.length >= 3) {
      setError("Bạn có thể chọn tối đa 3 phong cách.");
    } else {
      setFashionField("styles", [...fashionDraft.styles, style]);
    }
  }

  function toggleOccasion(occasion) {
    setFashionField(
      "occasions",
      fashionDraft.occasions.includes(occasion)
        ? fashionDraft.occasions.filter((item) => item !== occasion)
        : [...fashionDraft.occasions, occasion]
    );
  }

  async function saveFashionProfile(event) {
    event?.preventDefault();
    if (saving) return;
    const height = Number(fashionDraft.height);
    const weight = Number(fashionDraft.weight);
    const budgetMin = Number(fashionDraft.budgetMin);
    const budgetMax = Number(fashionDraft.budgetMax);
    if (!Number.isFinite(height) || height < 80 || height > 250) {
      setError("Chiều cao cần nằm trong khoảng 80–250 cm.");
      return;
    }
    if (!Number.isFinite(weight) || weight < 20 || weight > 350) {
      setError("Cân nặng cần nằm trong khoảng 20–350 kg.");
      return;
    }
    if (fashionDraft.styles.length > 3) {
      setError("Bạn có thể chọn tối đa 3 phong cách.");
      return;
    }
    if (
      fashionDraft.budgetMin === "" ||
      fashionDraft.budgetMax === "" ||
      !Number.isFinite(budgetMin) ||
      budgetMin < 0 ||
      !Number.isFinite(budgetMax) ||
      budgetMax < budgetMin
    ) {
      setError("Ngân sách cần hợp lệ và mức đến phải lớn hơn hoặc bằng mức từ.");
      return;
    }
    setSaving(true);
    if (isRealApi("ACCOUNT_API")) {
      try {
        const next = await updateProfile({
          fashionProfile: { ...fashionDraft, height, weight, budgetMin, budgetMax },
        });
        setFashionDraft(next.fashionProfile);
        setMessage("Hồ sơ thời trang đã lưu trên máy chủ.");
        setError("");
      } catch (failure) {
        setError(errorMessage(failure));
      } finally {
        setSaving(false);
      }
      return;
    }
    window.setTimeout(() => {
      const nextProfile = {
        ...fashionDraft,
        height,
        weight,
        budgetMin,
        budgetMax,
        style: fashionDraft.styles[0] || fashionDraft.style || "Minimalist",
        updatedAt: new Date().toISOString().split("T")[0],
      };
      updateProfile({ fashionProfile: nextProfile });
      setFashionDraft(nextProfile);
      setMessage("Hồ sơ thời trang đã được lưu.");
      setError("");
      setSaving(false);
    }, 300);
  }

  async function selectAvatar(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
      setError("Chỉ chấp nhận ảnh định dạng JPG, PNG hoặc WEBP.");
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setError("Dung lượng ảnh tối đa là 5 MB.");
      return;
    }
    setReadingAvatar(true);
    setError("");
    setMessage("");
    try {
      if (isRealApi("ACCOUNT_API")) {
        const updated = await uploadAvatar(file);
        acceptAccount(updated);
        setDraft((current) => ({ ...current, avatar: normalizeImageUrl(updated.avatar) }));
        setMessage("Tải lên ảnh đại diện thành công!");
      } else {
        const reader = new FileReader();
        reader.onload = () => {
          setDraft((current) => ({ ...current, avatar: reader.result }));
          setMessage("Ảnh đại diện đã được cập nhật.");
        };
        reader.readAsDataURL(file);
      }
    } catch (failure) {
      setError(errorMessage(failure) || "Không thể tải lên ảnh đại diện.");
    } finally {
      setReadingAvatar(false);
    }
  }

  function openModal(name) {
    setModal(name);
    setModalError("");
    if (name === "email")
      setModalValues({ email: draft.email, currentPassword: "", newPassword: "", confirmPassword: "" });
    else setModalValues({ email: "", currentPassword: "", newPassword: "", confirmPassword: "" });
  }

  function downloadProfile() {
    if (isRealApi("ACCOUNT_API")) {
      openModal("export");
      return;
    }
    const data = { profile: draft, fashionProfile: fashionDraft, exportedAt: new Date().toISOString() };
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `fashionai-profile-${draft.username || "me"}.json`;
    link.click();
    URL.revokeObjectURL(url);
    setMessage("Đã tải bản sao dữ liệu cá nhân.");
  }

  async function submitModal(event) {
    event.preventDefault();
    if (saving) return;
    if (isRealApi("ACCOUNT_API")) {
      setSaving(true);
      setModalError("");
      try {
        if (modal === "email") {
          const data = await changeEmail(modalValues.email.trim(), modalValues.currentPassword);
          const view = accountView(data);
          acceptAccount(view);
          setDraft(getProfile(view));
          setMessage("Đã cập nhật email thành công.");
        }
        if (modal === "password") {
          await changePassword({
            currentPassword: modalValues.currentPassword,
            newPassword: modalValues.newPassword,
            confirmNewPassword: modalValues.confirmPassword,
            confirmPassword: modalValues.confirmPassword,
          });
          setSecurity(await getSecurity());
          setMessage("Đã đổi mật khẩu thành công trên máy chủ.");
        }
        if (modal === "devices") {
          await logoutOtherSessions();
          setSessions(await getSessions());
          setMessage("Đã đăng xuất khỏi các thiết bị khác.");
        }
        if (modal === "delete") {
          const data = await requestDeletion({ password: modalValues.currentPassword, confirmation: "DELETE" });
          setMessage(data.message || "Đã gửi yêu cầu xóa tài khoản.");
        }
        if (modal === "export") {
          const data = await requestExport({ password: modalValues.currentPassword });
          setMessage(`Yêu cầu xuất dữ liệu: ${data.status}. Mã: ${data.requestId}`);
        }
        setModal("");
      } catch (failure) {
        setModalError(errorMessage(failure));
      } finally {
        setSaving(false);
      }
      return;
    }
    if (modal === "email") {
      if (!emailPattern.test(modalValues.email.trim())) {
        setModalError("Email không đúng định dạng.");
        return;
      }
      setField("email", modalValues.email.trim());
      setMessage("Email đã được cập nhật.");
    } else if (modal === "password") {
      if (!modalValues.currentPassword) {
        setModalError("Vui lòng nhập mật khẩu hiện tại.");
        return;
      }
      if (modalValues.newPassword.length < 8) {
        setModalError("Mật khẩu mới cần ít nhất 8 ký tự.");
        return;
      }
      if (modalValues.newPassword !== modalValues.confirmPassword) {
        setModalError("Mật khẩu xác nhận không khớp.");
        return;
      }
      setMessage("Mật khẩu đã được thay đổi thành công.");
    } else if (modal === "devices") {
      setMessage("Đã đăng xuất khỏi các thiết bị khác.");
    } else if (modal === "delete") {
      setMessage("Đã ghi nhận yêu cầu xóa tài khoản.");
    }
    setModal("");
  }

  const setModalField = (name, value) => setModalValues((current) => ({ ...current, [name]: value }));
  const verified = Boolean(session.emailVerified);

  return (
    <div className="mx-auto w-full max-w-5xl px-4 py-6 sm:px-6 lg:px-8">
      {accountLoading && (
        <p role="status" className="mb-3 text-xs text-muted">
          Đang đồng bộ hồ sơ máy chủ…
        </p>
      )}

      {/* ========================================================================= */}
      {/* TIKTOK STYLE PROFILE HEADER */}
      {/* ========================================================================= */}
      <section className="rounded-2xl border border-line bg-white p-6 shadow-sm sm:p-8">
        <div className="flex flex-col items-center text-center sm:flex-row sm:items-start sm:text-left sm:gap-8">
          {/* Avatar with Camera Overlay */}
          <div className="relative shrink-0">
            <div className="size-24 sm:size-28 overflow-hidden rounded-full border-4 border-primary/10 bg-neutral-soft shadow-inner">
              {draft.avatar ? (
                <button
                  type="button"
                  onClick={() => setAvatarPreviewOpen(true)}
                  aria-label="Xem ảnh đại diện kích thước lớn"
                  className="block size-full cursor-zoom-in focus-visible:outline-2 focus-visible:outline-primary"
                >
                  <img
                    src={draft.avatar}
                    alt={`Ảnh đại diện ${draft.name}`}
                    className="size-full object-cover"
                    onError={(e) => { e.currentTarget.src = emptyImage; }}
                  />
                </button>
              ) : (
                <div className="grid size-full place-items-center bg-primary-soft font-serif text-3xl font-bold text-primary">
                  {draft.name.charAt(0).toLocaleUpperCase("vi") || <UserRound size={32} />}
                </div>
              )}
            </div>

            <button
              type="button"
              onClick={() => fileRef.current?.click()}
              disabled={readingAvatar || saving}
              aria-label="Thay đổi ảnh đại diện (JPG, PNG, WEBP tối đa 5 MB)"
              title="Đổi ảnh đại diện"
              className="absolute bottom-0 right-0 grid size-8 place-items-center rounded-full bg-primary text-white shadow-md transition hover:bg-primary-dark focus-visible:outline-2 focus-visible:outline-primary"
            >
              {readingAvatar ? <RefreshCw size={14} className="animate-spin" /> : <Camera size={15} />}
            </button>
            <input
              ref={fileRef}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={selectAvatar}
              className="sr-only"
              aria-label="Chọn ảnh đại diện JPG, PNG hoặc WEBP"
            />
          </div>

          {/* User Details & Stats */}
          <div className="mt-4 min-w-0 flex-1 sm:mt-0">
            <div className="flex flex-wrap items-center justify-center gap-2 sm:justify-start">
              <h1 className="font-serif text-2xl font-bold text-ink sm:text-3xl">
                {draft.name}
              </h1>
              {verified && (
                <span title="Tài khoản đã xác minh email" className="text-primary">
                  <CheckCircle2 size={18} className="fill-primary text-white" />
                </span>
              )}
              {isMerchant && (
                <Badge variant="neutral" className="gap-1 border-primary/20 bg-primary-soft text-primary font-semibold text-[11px]">
                  <Store size={12} /> Nhà bán hàng
                </Badge>
              )}
            </div>

            <p className="mt-1 text-xs font-semibold text-muted">
              @{draft.username || "username"}
            </p>

            <p className="mt-2 text-xs leading-relaxed text-ink/80 max-w-xl">
              {draft.bio || "Chưa có tiểu sử cá nhân. Hãy cập nhật sở thích và gu thẩm mỹ của bạn."}
            </p>

            {/* Horizontal Stats Bar (TikTok style) */}
            <div className="mt-4 flex items-center justify-center gap-6 border-y border-line/60 py-3 sm:justify-start sm:gap-8">
              <button
                type="button"
                onClick={() => setActiveTab("posts")}
                className="group text-center focus-visible:outline-none"
              >
                <span className="block text-base font-bold text-ink group-hover:text-primary">
                  {userPosts.length}
                </span>
                <span className="text-[11px] text-muted uppercase tracking-wider">
                  Bài đăng
                </span>
              </button>

              <button
                type="button"
                onClick={() => setFollowModal("followers")}
                className="group text-center focus-visible:outline-none"
              >
                <span className="block text-base font-bold text-ink group-hover:text-primary">
                  {followers.length}
                </span>
                <span className="text-[11px] text-muted uppercase tracking-wider">
                  Người theo dõi
                </span>
              </button>

              <button
                type="button"
                onClick={() => setFollowModal("following")}
                className="group text-center focus-visible:outline-none"
              >
                <span className="block text-base font-bold text-ink group-hover:text-primary">
                  {following.length}
                </span>
                <span className="text-[11px] text-muted uppercase tracking-wider">
                  Đang theo dõi
                </span>
              </button>
            </div>

            {/* Quick Action Buttons */}
            <div className="mt-4 flex flex-wrap items-center justify-center gap-2.5 sm:justify-start">
              <Button
                type="button"
                size="sm"
                variant={activeTab === "personal" ? "primary" : "outline"}
                icon={<Edit2 size={13} />}
                onClick={() => setActiveTab("personal")}
              >
                Chỉnh sửa hồ sơ
              </Button>

              <Button
                type="button"
                size="sm"
                variant={activeTab === "privacy" ? "primary" : "outline"}
                icon={<ShieldCheck size={13} />}
                onClick={() => setActiveTab("privacy")}
              >
                Cài đặt & Bảo mật
              </Button>

              {!isMerchant && <Button type="button" size="sm" variant="outline" icon={<Store size={13} />} onClick={() => navigate("/profile/merchant-registration")}>Đăng ký nhà bán hàng</Button>}
              {isMerchant && (
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  icon={<Store size={13} />}
                  onClick={() => navigate("/merchant/products")}
                  className="border border-line"
                >
                  Quản lý bán hàng
                </Button>
              )}
            </div>
          </div>
        </div>
      </section>

      {/* Status Messages */}
      {message && (
        <div role="status" className="mt-4 flex items-start gap-2 rounded-lg border border-success/20 bg-success-soft px-4 py-3 text-xs text-success">
          <CheckCircle2 size={16} className="mt-0.5 shrink-0" />
          {message}
        </div>
      )}
      {error && (
        <div role="alert" className="mt-4 flex items-start gap-2 rounded-lg border border-danger/20 bg-danger/5 px-4 py-3 text-xs text-danger">
          <AlertCircle size={16} className="mt-0.5 shrink-0" />
          {error}
        </div>
      )}

      {/* ========================================================================= */}
      {/* TIKTOK STYLE NAVIGATION TABS */}
      {/* ========================================================================= */}
      <nav role="tablist" className="mt-6 flex overflow-x-auto border-b border-line gap-1 sm:gap-2" aria-label="Mục tài khoản">
        {visibleTabs.map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={isActive}
              onClick={() => setActiveTab(tab.id)}
              className={`inline-flex items-center gap-1.5 whitespace-nowrap border-b-2 px-3 py-3 text-xs font-semibold transition ${
                isActive
                  ? "border-primary text-primary"
                  : "border-transparent text-muted hover:border-line hover:text-ink"
              }`}
            >
              <Icon size={14} />
              <span>{tab.label}</span>
              {tab.id === "posts" && userPosts.length > 0 && (
                <span className="rounded-full bg-neutral-soft px-1.5 py-0.2 text-[10px] text-muted">
                  {userPosts.length}
                </span>
              )}
              {tab.id === "shop-products" && shopProducts.length > 0 && (
                <span className="rounded-full bg-primary-soft px-1.5 py-0.2 text-[10px] font-semibold text-primary">
                  {shopProducts.length}
                </span>
              )}
              {tab.id === "saved-posts" && savedPosts.length > 0 && (
                <span className="rounded-full bg-neutral-soft px-1.5 py-0.2 text-[10px] text-muted">
                  {savedPosts.length}
                </span>
              )}
              {tab.id === "saved-outfits" && savedOutfits.length > 0 && (
                <span className="rounded-full bg-neutral-soft px-1.5 py-0.2 text-[10px] text-muted">
                  {savedOutfits.length}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      {/* ========================================================================= */}
      {/* TAB CONTENT: SẢN PHẨM CỦA SHOP (CHỈ HIỆN VỚI NHÀ BÁN HÀNG) */}
      {/* ========================================================================= */}
      {isMerchant && activeTab === "shop-products" && (
        <div className="mt-6">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-serif text-lg font-bold text-ink">Sản phẩm của cửa hàng</h2>
              <p className="text-xs text-muted">Hiển thị các sản phẩm bạn đang quản lý trong Studio Nhà bán hàng.</p>
            </div>
            <Button to="/merchant/products" size="sm" variant="outline" icon={<Store size={14} />}>
              Quản lý trong Studio
            </Button>
          </div>

          {shopProductsError && (
            <div role="alert" className="mb-4 rounded-lg border border-danger/20 bg-danger/5 px-4 py-3 text-xs text-danger">
              {shopProductsError}
            </div>
          )}

          {loadingShopProducts ? (
            <Card className="py-12 text-center text-xs text-muted">Đang tải sản phẩm của shop…</Card>
          ) : shopProducts.length === 0 ? (
            <Card className="py-12 text-center">
              <Store size={36} className="mx-auto mb-2 text-muted/60" />
              <h3 className="text-sm font-semibold text-ink">Chưa có sản phẩm nào</h3>
              <p className="mx-auto mt-1 max-w-sm text-xs text-muted">
                Thêm sản phẩm trong Studio Nhà bán hàng để hiển thị trên trang cá nhân và gắn thẻ vào bài đăng cộng đồng.
              </p>
              <Button to="/merchant/products" size="sm" className="mt-4">
                Thêm sản phẩm ngay
              </Button>
            </Card>
          ) : (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 lg:grid-cols-4">
              {shopProducts.map((product) => {
                const pid = product.id ?? product.productId ?? product.product_id;
                const img = normalizeImageUrl(
                  product.imageUrl || product.image_url || product.images?.[0]?.imageUrl || product.images?.[0] || "",
                );
                const buyUrl = (product.externalUrl || product.productUrl || product.product_url || product.shopUrl || "").trim();
                const isActive = String(product.status || "active").toLowerCase() === "active";
                return (
                  <article
                    key={pid}
                    className="group flex flex-col overflow-hidden rounded-xl border border-line bg-white shadow-xs transition hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-md"
                  >
                    <div className="relative aspect-[4/5] overflow-hidden bg-neutral-soft">
                      <img
                        src={img || emptyImage}
                        alt={product.name}
                        className="size-full object-cover transition duration-300 group-hover:scale-105"
                        loading="lazy"
                        onError={(e) => { e.currentTarget.src = emptyImage; }}
                      />
                      <span
                        className={`absolute top-2 right-2 rounded-full px-2 py-0.5 text-[10px] font-semibold backdrop-blur ${
                          isActive ? "bg-success-soft/95 text-success" : "bg-neutral-soft/95 text-muted"
                        }`}
                      >
                        {isActive ? "Đang bán" : product.status || "Tạm ẩn"}
                      </span>
                    </div>
                    <div className="flex flex-1 flex-col p-3">
                      <h3 className="line-clamp-2 text-xs font-semibold text-ink">{product.name}</h3>
                      <p className="mt-1.5 text-sm font-bold text-primary">
                        {product.price != null ? formatPrice(product.price) : "Liên hệ"}
                      </p>
                      <div className="mt-auto flex items-center justify-between gap-2 pt-3">
                        <span className="truncate text-[10px] text-muted">
                          {product.categoryName || product.marketplace || "Kho FashionAI"}
                        </span>
                        {buyUrl ? (
                          <a
                            href={buyUrl}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex shrink-0 items-center gap-1 text-[11px] font-semibold text-primary hover:underline"
                          >
                            Xem <ExternalLink size={11} />
                          </a>
                        ) : (
                          <Link
                            to="/merchant/products"
                            className="inline-flex shrink-0 items-center gap-1 text-[11px] font-semibold text-primary hover:underline"
                          >
                            Sửa
                          </Link>
                        )}
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB CONTENT: BÀI ĐĂNG (TIKTOK STYLE GRID) */}
      {/* ========================================================================= */}
      {activeTab === "posts" && (
        <div className="mt-6">
          {userPosts.length === 0 ? (
            <Card className="py-12 text-center">
              <Grid size={36} className="mx-auto mb-2 text-muted/60" />
              <h3 className="font-semibold text-sm text-ink">Chưa có bài đăng nào</h3>
              <p className="mt-1 text-xs text-muted max-w-sm mx-auto">
                Chia sẻ phong cách, outfit thường ngày hoặc kinh nghiệm phối đồ lên cộng đồng FashionAI.
              </p>
              <Button to="/community/create" size="sm" className="mt-4">
                Tạo bài đăng đầu tiên
              </Button>
            </Card>
          ) : (
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 sm:gap-4">
              {userPosts.map((post) => (
                <Link
                  key={post.id}
                  to={`/community/${post.id}`}
                  className="group relative aspect-[3/4] overflow-hidden rounded-xl border border-line bg-neutral-soft shadow-sm"
                >
                  <img
                    src={post.image || emptyImage}
                    alt={post.title}
                    className="size-full object-cover transition duration-300 group-hover:scale-105"
                    onError={(e) => { e.currentTarget.src = emptyImage; }}
                  />
                  <div className="absolute inset-0 bg-gradient-to-t from-black/60 via-transparent to-transparent opacity-0 transition group-hover:opacity-100 flex flex-col justify-end p-3 text-white">
                    <p className="truncate text-xs font-semibold">{post.title}</p>
                    <div className="mt-1 flex items-center gap-3 text-[11px]">
                      <span className="flex items-center gap-1">
                        <Heart size={12} fill="white" /> {post.likeCount || 0}
                      </span>
                    </div>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB CONTENT: BÀI VIẾT ĐÃ LƯU (TIKTOK / INSTAGRAM STYLE GRID) */}
      {/* ========================================================================= */}
      {activeTab === "saved-posts" && (
        <div className="mt-6">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="font-semibold text-sm text-ink">Bài viết đã lưu</h3>
              <p className="text-xs text-muted">
                Các bài viết và outfit thời trang từ cộng đồng bạn đã lưu để xem lại sau.
              </p>
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              icon={<RefreshCw size={13} className={loadingSavedPosts ? "animate-spin" : ""} />}
              onClick={loadSavedPosts}
              loading={loadingSavedPosts}
            >
              Làm mới
            </Button>
          </div>

          {savedPostsError && (
            <div className="mb-4 flex items-center justify-between rounded-lg bg-danger-soft p-3 text-xs text-danger">
              <span>{savedPostsError}</span>
              <button type="button" onClick={loadSavedPosts} className="underline font-semibold">Thử lại</button>
            </div>
          )}

          {loadingSavedPosts && savedPosts.length === 0 ? (
            <Card className="py-12 text-center text-xs text-muted">
              Đang tải danh sách bài viết đã lưu từ máy chủ...
            </Card>
          ) : savedPosts.length === 0 ? (
            <Card className="py-12 text-center">
              <Bookmark size={36} className="mx-auto mb-2 text-muted/60" />
              <h3 className="font-semibold text-sm text-ink">Chưa có bài viết đã lưu nào</h3>
              <p className="mt-1 text-xs text-muted max-w-sm mx-auto">
                Nhấn biểu tượng "Lưu bài viết" trên bất kỳ bài đăng nào trong cộng đồng để lưu lại tại đây.
              </p>
              <Button to="/community" size="sm" className="mt-4">
                Khám phá cộng đồng
              </Button>
            </Card>
          ) : (
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 sm:gap-4">
              {savedPosts.map((post) => (
                <div
                  key={post.id}
                  className="group relative aspect-[3/4] overflow-hidden rounded-xl border border-line bg-neutral-soft shadow-sm"
                >
                  <Link
                    to={`/community/${post.id}`}
                    className="absolute inset-0 size-full"
                  >
                    <img
                      src={post.image || emptyImage}
                      alt={post.title}
                      className="size-full object-cover transition duration-300 group-hover:scale-105"
                      onError={(e) => { e.currentTarget.src = emptyImage; }}
                    />
                    <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-transparent to-transparent opacity-0 transition group-hover:opacity-100 flex flex-col justify-end p-3 text-white">
                      <p className="truncate text-xs font-semibold">{post.title}</p>
                      <div className="mt-1 flex items-center justify-between text-[11px]">
                        <span className="flex items-center gap-1">
                          <Heart size={12} fill="white" /> {post.likeCount || 0}
                        </span>
                        {post.authorName && (
                          <span className="text-[10px] text-white/80 truncate max-w-[100px]">@{post.authorName}</span>
                        )}
                      </div>
                    </div>
                  </Link>
                  <button
                    type="button"
                    title="Bỏ lưu bài viết"
                    onClick={(e) => handleUnsavePost(e, post.id)}
                    className="absolute top-2 right-2 z-10 rounded-full bg-white/90 p-1.5 text-primary shadow-sm backdrop-blur transition hover:bg-white hover:scale-110 focus:outline-none"
                  >
                    <Bookmark size={14} fill="currentColor" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB CONTENT: OUTFITS ĐÃ LƯU */}
      {/* ========================================================================= */}
      {activeTab === "saved-outfits" && (
        <div className="mt-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-ink">Danh sách outfit bạn yêu thích</h2>
            <Button
              variant="outline"
              size="sm"
              icon={<RefreshCw size={13} />}
              onClick={loadSavedOutfits}
              loading={loadingSavedOutfits}
            >
              Làm mới
            </Button>
          </div>

          {savedOutfitsError && (
            <div className="rounded-md border border-danger/20 bg-danger/5 p-4 text-xs text-danger flex items-center justify-between">
              <span>{savedOutfitsError}</span>
              <button type="button" onClick={loadSavedOutfits} className="underline font-semibold">Thử lại</button>
            </div>
          )}

          {loadingSavedOutfits ? (
            <Card className="p-8 text-center text-xs text-muted">
              Đang tải danh sách outfits đã lưu từ SQL Server...
            </Card>
          ) : savedOutfits.length === 0 ? (
            <Card className="p-8 text-center">
              <Bookmark size={32} className="mx-auto text-muted mb-2" />
              <h3 className="text-sm font-semibold text-ink">Chưa có outfit nào được lưu</h3>
              <p className="text-xs text-muted mt-1 max-w-sm mx-auto">
                Khi trải nghiệm AI Stylist, bạn có thể nhấn "Lưu outfit" để lưu lại những bộ phối ưng ý nhất tại đây.
              </p>
              <Button to="/ai-stylist" size="sm" className="mt-4">
                Đến AI Stylist để phối đồ
              </Button>
            </Card>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {savedOutfits.map((outfit) => {
                const totalPrice = (outfit.items || []).reduce(
                  (sum, i) => sum + (Number(i.price) || 0),
                  0
                );
                const isRenaming = renamingOutfitId === outfit.id;

                return (
                  <Card key={outfit.id} className="p-4 flex flex-col justify-between">
                    <div>
                      <div className="flex items-start justify-between gap-2 border-b border-divider pb-2.5">
                        {isRenaming ? (
                          <div className="flex items-center gap-1.5 w-full">
                            <input
                              type="text"
                              value={renameText}
                              onChange={(e) => setRenameText(e.target.value)}
                              className="w-full text-xs font-semibold p-1 border border-primary rounded"
                              autoFocus
                            />
                            <button
                              type="button"
                              onClick={() => handleRenameSubmit(outfit.id)}
                              disabled={savingRename}
                              className="text-success p-1 hover:bg-slate-100 rounded"
                            >
                              <Check size={14} />
                            </button>
                            <button
                              type="button"
                              onClick={() => setRenamingOutfitId(null)}
                              className="text-muted p-1 hover:bg-slate-100 rounded"
                            >
                              <X size={14} />
                            </button>
                          </div>
                        ) : (
                          <>
                            <h3 className="font-semibold text-sm text-ink truncate">{outfit.name}</h3>
                            <button
                              type="button"
                              onClick={() => {
                                setRenamingOutfitId(outfit.id);
                                setRenameText(outfit.name);
                              }}
                              className="text-muted hover:text-primary transition shrink-0 p-0.5"
                              title="Đổi tên outfit"
                            >
                              <Edit2 size={13} />
                            </button>
                          </>
                        )}
                      </div>

                      {outfit.notes && (
                        <p className="mt-2 text-xs text-muted italic line-clamp-2">
                          "{outfit.notes}"
                        </p>
                      )}

                      <div className="mt-3 space-y-1.5">
                        {(outfit.items || []).map((item, idx) => (
                          <div key={item.id || idx} className="text-xs flex justify-between gap-2">
                            <span className="text-ink truncate">{item.name}</span>
                            <span className="text-muted shrink-0 font-medium">{formatPrice(item.price)}</span>
                          </div>
                        ))}
                      </div>
                    </div>

                    <div className="mt-4 border-t border-divider pt-3 flex items-center justify-between">
                      <div>
                        <span className="text-[10px] text-muted block">Tổng giá trị</span>
                        <strong className="text-sm text-primary">{formatPrice(totalPrice)}</strong>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleDeleteSavedOutfit(outfit.id)}
                        className="text-xs text-muted hover:text-danger flex items-center gap-1 transition"
                      >
                        <Trash2 size={13} /> Xóa
                      </button>
                    </div>
                  </Card>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB CONTENT: LỊCH SỬ AI STYLIST */}
      {/* ========================================================================= */}
      {activeTab === "history" && (
        <div className="mt-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-ink">Lịch sử phân tích & gợi ý trang phục</h2>
            <Button
              variant="outline"
              size="sm"
              icon={<RefreshCw size={13} />}
              onClick={loadHistory}
              loading={loadingHistory}
            >
              Làm mới
            </Button>
          </div>

          {historyError && (
            <div className="rounded-md border border-danger/20 bg-danger/5 p-4 text-xs text-danger flex items-center justify-between">
              <span>{historyError}</span>
              <button type="button" onClick={loadHistory} className="underline font-semibold">Thử lại</button>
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
                    onClick={() => handleViewHistoryDetail(hist.id)}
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
      )}

      {/* ========================================================================= */}
      {/* TAB CONTENT: GU THỜI TRANG */}
      {/* ========================================================================= */}
      {activeTab === "style" && (
        <div className="mt-6 grid items-start gap-5 lg:grid-cols-[1.65fr_0.95fr]">
          <Card className="p-4 sm:p-5">
            <h2 className="mb-4 text-sm font-semibold text-ink">Thông số & sở thích cá nhân</h2>

            <div className="grid gap-4 border-b border-line pb-4 sm:grid-cols-2">
              <Input
                label="Chiều cao (cm)"
                type="number"
                inputMode="numeric"
                min="80"
                max="250"
                value={fashionDraft.height}
                onChange={(event) =>
                  setFashionField("height", event.target.value === "" ? "" : Number(event.target.value))
                }
                error={
                  fashionDraft.height !== "" && (fashionDraft.height < 80 || fashionDraft.height > 250)
                    ? "Nhập chiều cao từ 80–250 cm."
                    : undefined
                }
              />
              <Input
                label="Cân nặng (kg)"
                type="number"
                inputMode="numeric"
                min="20"
                max="350"
                value={fashionDraft.weight}
                onChange={(event) =>
                  setFashionField("weight", event.target.value === "" ? "" : Number(event.target.value))
                }
                error={
                  fashionDraft.weight !== "" && (fashionDraft.weight < 20 || fashionDraft.weight > 350)
                    ? "Nhập cân nặng từ 20–350 kg."
                    : undefined
                }
              />
              <p className="-mt-2 text-[10px] text-muted sm:col-span-2">
                Mẫu gợi ý:{" "}
                {fashionDraft.height && fashionDraft.height >= 80 && fashionDraft.height <= 250
                  ? formatHeight(fashionDraft.height)
                  : "—"}
                <span className="mt-1 block">
                  Thông số hỗ trợ AI Stylist gợi ý tỷ lệ trang phục tôn dáng.
                </span>
              </p>
            </div>

            <section className="border-b border-line py-4" aria-labelledby="fashion-styles-heading">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h3 id="fashion-styles-heading" className="text-xs font-semibold text-ink">
                  Phong cách thẩm mỹ ưa thích
                </h3>
                <span className="text-[10px] text-muted">Đã chọn {fashionDraft.styles.length}/3</span>
              </div>
              <div className="flex flex-wrap gap-2">
                {fashionStyles.map((style) => {
                  const selected = fashionDraft.styles.includes(style);
                  return (
                    <button
                      key={style}
                      type="button"
                      aria-pressed={selected}
                      onClick={() => toggleFashionStyle(style)}
                      className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-[11px] transition focus-visible:outline-2 focus-visible:outline-primary ${
                        selected
                          ? "border-primary/20 bg-primary-soft text-primary font-semibold"
                          : "border-line bg-neutral-soft text-neutral hover:border-primary/50 hover:text-primary"
                      }`}
                    >
                      <span aria-hidden="true">{selected ? "✓" : "○"}</span>
                      {formatStyleLabel(style)}
                    </button>
                  );
                })}
              </div>
              <p className="mt-2.5 text-[10px] text-muted">Chọn tối đa 3 phong cách để AI tập trung gợi ý.</p>
            </section>

            <section className="border-b border-line py-4" aria-labelledby="fashion-budget-heading">
              <h3 id="fashion-budget-heading" className="mb-3 text-xs font-semibold text-ink">
                Ngân sách cho một outfit
              </h3>
              <div className="grid gap-4 sm:grid-cols-2">
                {[["budgetMin", "Từ (VNĐ)"], ["budgetMax", "Đến (VNĐ)"]].map(([field, label]) => (
                  <Input
                    key={field}
                    label={label}
                    inputMode="numeric"
                    value={
                      fashionDraft[field] === "" || fashionDraft[field] === null || fashionDraft[field] === undefined
                        ? ""
                        : focusedBudgetField === field
                          ? String(fashionDraft[field])
                          : formatPrice(Number(fashionDraft[field])).replace(" ₫", "")
                    }
                    onFocus={() => setFocusedBudgetField(field)}
                    onBlur={() => setFocusedBudgetField((current) => (current === field ? null : current))}
                    onChange={(event) => {
                      const digits = event.target.value.replace(/\D/g, "");
                      setFashionField(field, digits === "" ? "" : Number(digits));
                    }}
                    error={
                      fashionDraft[field] !== "" && Number(fashionDraft[field]) < 0
                        ? "Ngân sách không thể âm."
                        : undefined
                    }
                  />
                ))}
              </div>
            </section>

            <fieldset className="pt-4">
              <legend className="mb-3 text-xs font-semibold text-ink">Dịp sử dụng thường xuyên</legend>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {fashionOccasions.map((occasion) => (
                  <label key={occasion} className="flex cursor-pointer items-center gap-2 text-[11px] text-ink">
                    <input
                      type="checkbox"
                      checked={fashionDraft.occasions.includes(occasion)}
                      onChange={() => toggleOccasion(occasion)}
                      className="size-3.5 accent-primary"
                    />
                    {formatOccasionLabel(occasion)}
                  </label>
                ))}
              </div>
            </fieldset>

            <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
              <p className="text-[10px] text-muted">
                {fashionDraft.updatedAt
                  ? `Cập nhật gần nhất: ${formatDate(fashionDraft.updatedAt)}`
                  : "Chưa có dữ liệu đã lưu."}
              </p>
              <div className="flex items-center gap-3">
                <Button type="button" onClick={saveFashionProfile} loading={saving} disabled={!fashionDirty}>
                  Lưu hồ sơ thời trang
                </Button>
              </div>
            </div>
          </Card>

          <aside className="space-y-4">
            <Card className="overflow-hidden p-2.5">
              <img
                src={draft.avatar || fashionHero}
                alt={`Phong cách của ${draft.name}`}
                className="aspect-[4/5] w-full rounded-md bg-neutral-soft object-cover object-center"
                onError={(e) => { e.currentTarget.src = fashionHero; }}
              />
              <div className="px-2 pb-2 pt-3">
                <h3 className="text-sm font-semibold text-ink">Gu của {draft.name}</h3>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {fashionDraft.height && fashionDraft.weight && (
                    <Badge variant="neutral">
                      {formatHeight(fashionDraft.height)} / {fashionDraft.weight}kg
                    </Badge>
                  )}
                  {fashionDraft.styles.length ? (
                    fashionDraft.styles.map((style) => (
                      <Badge key={style} variant="primary">
                        {style}
                      </Badge>
                    ))
                  ) : (
                    <span className="text-[11px] text-muted">Chưa chọn phong cách</span>
                  )}
                </div>
              </div>
            </Card>
          </aside>
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB CONTENT: CHỈNH SỬA HỒ SƠ */}
      {/* ========================================================================= */}
      {activeTab === "personal" && (
        <form id="profile-form" onSubmit={saveProfile} className="mt-6 max-w-2xl space-y-5">
          <Card className="p-5 sm:p-6 space-y-4">
            <h2 className="text-sm font-semibold text-ink border-b border-line pb-3">
              Thông tin hiển thị
            </h2>

            <div className="grid gap-4 sm:grid-cols-2">
              <Input
                label="Tên hiển thị"
                value={draft.name}
                onChange={(event) => setField("name", event.target.value)}
                maxLength={80}
                autoComplete="name"
              />
              <Input
                label="Tên người dùng"
                value={draft.username}
                onChange={(event) => setField("username", event.target.value)}
                maxLength={24}
                autoComplete="username"
              />
            </div>

            <div>
              <label htmlFor="profile-bio" className="mb-2 block text-xs font-semibold text-ink">
                Tiểu sử (Bio)
              </label>
              <textarea
                id="profile-bio"
                value={draft.bio}
                onChange={(event) => setField("bio", event.target.value)}
                maxLength={1500}
                rows={3}
                placeholder="Giới thiệu bản thân, phong cách thời trang bạn theo đuổi..."
                className="w-full resize-y rounded-md border border-line bg-white px-3 py-2.5 text-xs leading-5 text-ink outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft"
              />
              <p className="mt-1 text-[10px] text-muted">{draft.bio.length} / 1.500 ký tự</p>
            </div>

            <div className="border-t border-line pt-4">
              <label className="flex items-start gap-2 text-xs text-ink cursor-pointer">
                <input
                  type="checkbox"
                  checked={draft.publicProfile}
                  onChange={(event) => setField("publicProfile", event.target.checked)}
                  className="mt-0.5 size-3.5 accent-primary"
                />
                Cho phép người dùng khác tìm thấy hồ sơ của tôi trên trang Cộng đồng
              </label>
            </div>

            <div className="flex justify-end gap-3 pt-3">
              <Button type="submit" loading={saving} disabled={!dirty || readingAvatar}>
                Lưu hồ sơ
              </Button>
            </div>
          </Card>
        </form>
      )}

      {/* ========================================================================= */}
      {/* TAB CONTENT: CÀI ĐẶT & BẢO MẬT */}
      {/* ========================================================================= */}
      {activeTab === "privacy" && (
        <div className="mt-6 max-w-2xl space-y-5">
          <Card className="p-5 sm:p-6 space-y-4">
            <h2 className="text-sm font-semibold text-ink border-b border-line pb-3">
              Tài khoản & Đăng nhập
            </h2>

            <div>
              <label className="block text-xs font-semibold text-ink mb-1">Email tài khoản</label>
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line p-3">
                <div className="min-w-0">
                  <p className="truncate text-xs font-medium text-ink">{draft.email}</p>
                  <p className="text-[10px] text-muted">
                    {verified ? "Đã xác minh" : "Chưa xác minh"}
                  </p>
                </div>
                <Button type="button" variant="outline" size="sm" onClick={() => openModal("email")}>
                  Thay đổi email
                </Button>
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-ink mb-1">Mật khẩu</label>
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line p-3">
                <div>
                  <p className="text-xs font-medium text-ink">••••••••••••</p>
                  <p className="text-[10px] text-muted">
                    Lần đổi gần nhất: {formatDate(security?.lastPasswordChangedAt || session.lastPasswordChangedAt)}
                  </p>
                </div>
                <Button type="button" variant="outline" size="sm" icon={<LockKeyhole size={13} />} onClick={() => openModal("password")}>
                  Đổi mật khẩu
                </Button>
              </div>
            </div>

            <div className="border-t border-line pt-4">
              <h3 className="text-xs font-semibold text-ink mb-2">Phiên đăng nhập & Thiết bị</h3>
              <p className="text-xs text-muted mb-3">
                {isRealApi("ACCOUNT_API")
                  ? `${security?.currentBrowser || "Trình duyệt hiện tại"} · ${security?.currentOperatingSystem || "Thiết bị"} · ${sessions.length} phiên hoạt động`
                  : "Phiên hiện tại · Chrome · Windows"}
              </p>
              <Button type="button" variant="outline" size="sm" icon={<LogOut size={13} />} onClick={() => openModal("devices")}>
                Đăng xuất các thiết bị khác
              </Button>
            </div>

            <div className="border-t border-line pt-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="text-xs font-semibold text-ink">Bản sao dữ liệu cá nhân</h3>
                <p className="text-[11px] text-muted">Xuất toàn bộ thông tin hồ sơ và sở thích dưới dạng JSON.</p>
              </div>
              <Button type="button" variant="outline" size="sm" icon={<Download size={13} />} onClick={downloadProfile}>
                Tải dữ liệu
              </Button>
            </div>

            <div className="border-t border-line pt-4">
              <button
                type="button"
                onClick={() => openModal("delete")}
                className="inline-flex items-center gap-1.5 text-xs text-danger hover:underline font-medium"
              >
                <Trash2 size={13} /> Yêu cầu xóa tài khoản vĩnh viễn
              </button>
            </div>
          </Card>
        </div>
      )}

      {/* ========================================================================= */}
      {/* FOLLOWERS / FOLLOWING MODAL (TIKTOK STYLE) */}
      {/* ========================================================================= */}
      {followModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          role="presentation"
          onClick={(e) => { if (e.target === e.currentTarget) setFollowModal(null); }}
        >
          <div className="w-full max-w-sm rounded-xl bg-white p-5 shadow-2xl">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <h3 className="font-serif text-base font-bold text-ink">
                {followModal === "followers" ? "Người theo dõi" : "Đang theo dõi"}
              </h3>
              <button
                type="button"
                onClick={() => setFollowModal(null)}
                className="grid size-7 place-items-center rounded-full text-muted hover:bg-neutral-soft hover:text-ink"
              >
                <X size={16} />
              </button>
            </div>

            <div className="mt-3 max-h-80 overflow-y-auto divide-y divide-line/60">
              {followModal === "followers" ? (
                followers.length === 0 ? (
                  <p className="py-8 text-center text-xs text-muted">Chưa có người theo dõi nào.</p>
                ) : (
                  followers.map((user) => {
                    const uid = user.userId || user.id;
                    return (
                      <Link
                        key={uid}
                        to={isCurrentUserId(session, uid) ? "/profile" : `/profile/${uid}`}
                        onClick={() => setFollowModal(null)}
                        className="-mx-1.5 flex items-center gap-3 rounded-lg px-1.5 py-2.5 transition hover:bg-neutral-soft/60"
                      >
                        <img
                          src={normalizeImageUrl(user.avatarUrl)}
                          alt=""
                          className="size-9 rounded-full object-cover"
                          onError={(e) => { e.currentTarget.src = emptyImage; }}
                        />
                        <div className="min-w-0 flex-1">
                          <p className="truncate text-xs font-semibold text-ink">
                            {user.displayName || user.name}
                          </p>
                          <p className="truncate text-[11px] text-muted">
                            @{user.username || `user${uid}`}
                          </p>
                        </div>
                      </Link>
                    );
                  })
                )
              ) : following.length === 0 ? (
                <p className="py-8 text-center text-xs text-muted">Chưa theo dõi người dùng nào.</p>
              ) : (
                following.map((user) => {
                  const uid = user.userId || user.id;
                  return (
                    <Link
                      key={uid}
                      to={isCurrentUserId(session, uid) ? "/profile" : `/profile/${uid}`}
                      onClick={() => setFollowModal(null)}
                      className="-mx-1.5 flex items-center gap-3 rounded-lg px-1.5 py-2.5 transition hover:bg-neutral-soft/60"
                    >
                      <img
                        src={normalizeImageUrl(user.avatarUrl)}
                        alt=""
                        className="size-9 rounded-full object-cover"
                        onError={(e) => { e.currentTarget.src = emptyImage; }}
                      />
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-xs font-semibold text-ink">
                          {user.displayName || user.name}
                        </p>
                        <p className="truncate text-[11px] text-muted">
                          @{user.username || `user${uid}`}
                        </p>
                      </div>
                    </Link>
                  );
                })
              )}
            </div>
          </div>
        </div>
      )}

      {/* Account Modals */}
      {modal && (
        <ProfileDialog
          live={isRealApi("ACCOUNT_API")}
          saving={saving}
          modal={modal}
          modalValues={modalValues}
          modalError={modalError}
          submitModal={submitModal}
          setModalField={setModalField}
          onClose={() => setModal("")}
        />
      )}

      {avatarPreviewOpen && draft.avatar && (
        <div
          className="fixed inset-0 z-[60] grid place-items-center bg-black/80 p-4"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) setAvatarPreviewOpen(false);
          }}
        >
          <section
            role="dialog"
            aria-modal="true"
            aria-label={`Ảnh đại diện ${draft.name}`}
            className="relative"
          >
            <button
              type="button"
              onClick={() => setAvatarPreviewOpen(false)}
              aria-label="Đóng ảnh đại diện"
              className="absolute -top-3 -right-3 grid size-9 place-items-center rounded-full bg-white text-ink shadow-lg hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary"
            >
              <X size={18} aria-hidden="true" />
            </button>
            <img
              src={draft.avatar}
              alt={`Ảnh đại diện ${draft.name}`}
              className="max-h-[85vh] max-w-[90vw] rounded-lg object-contain shadow-2xl"
              onError={(event) => { event.currentTarget.src = emptyImage; }}
            />
          </section>
        </div>
      )}

      {/* Footer link & Logout */}
      <div className="mt-8 text-right text-xs text-muted">
        <Link to="/" className="hover:text-primary">
          Quay lại trang chủ
        </Link>{" "}
        ·{" "}
        <button
          type="button"
          onClick={() => {
            logout();
            navigate("/login", { replace: true });
          }}
          className="hover:text-primary font-medium"
        >
          Đăng xuất tài khoản
        </button>
      </div>
    </div>
  );
}
