import { isRealApi } from "../../config/features";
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
import ProfileShopProductsTab from "../../components/profile/ProfileShopProductsTab";
import { ProfilePostsTab, ProfileSavedPostsTab } from "../../components/profile/ProfilePostsTab";
import ProfileSavedOutfitsTab from "../../components/profile/ProfileSavedOutfitsTab";
import ProfileHistoryTab from "../../components/profile/ProfileHistoryTab";
import {
  ProfilePersonalTab,
  ProfilePrivacyTab,
  ProfileStyleTab,
} from "../../components/profile/ProfileSettingsTabs";
import {
  ProfileAvatarLightbox,
  ProfileFollowModal,
} from "../../components/profile/ProfileFollowAndAvatarModals";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import {
  AlertCircle,
  Bookmark,
  BookmarkCheck,
  Camera,
  CheckCircle2,
  Edit2,
  Grid,
  History,
  RefreshCw,
  ShieldCheck,
  Store,
  UserRound,
} from "lucide-react";
import { useAuth } from "../../hooks/useAuth";
import useActiveMasterData from "../../hooks/useActiveMasterData";
import Badge from "../../components/common/Badge";
import Button from "../../components/common/Button";
import {
  mockFashionProfile,
  occasions as mockFashionOccasions,
  styles as mockFashionStyles,
} from "../../mocks/recommend";
import { formatDateTime } from "../../utils/formatPrice";
import {
  getSavedOutfits,
  updateSavedOutfit,
  deleteSavedOutfit,
} from "../../services/savedOutfitService";
import {
  getRecommendationHistory,
  getRecommendationHistoryDetail,
} from "../../services/historyService";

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
  return formatDateTime(value, "Chưa ghi nhận");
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
  const realAccount = isRealApi("ACCOUNT_API");
  const styleData = useActiveMasterData("StyleTag", realAccount);
  const occasionData = useActiveMasterData("Occasion", realAccount);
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
    if (!window.confirm("Bạn có chắc chắn muốn xóa outfit này khỏi danh sách đã lưu?")) return false;
    try {
      await deleteSavedOutfit(id);
      setSavedOutfits((prev) => prev.filter((o) => o.id !== id));
      setMessage("Đã xóa outfit thành công.");
      return true;
    } catch (err) {
      setError(err.response?.data?.detail || err.message || "Xóa outfit thất bại.");
      return false;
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
    const timer = window.setTimeout(() => {
      if (activeTab === "saved-posts") {
        loadSavedPosts();
      } else if (activeTab === "saved-outfits") {
        loadSavedOutfits();
      } else if (activeTab === "history") {
        loadHistory();
      }
    }, 0);
    return () => window.clearTimeout(timer);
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

      {isMerchant && activeTab === "shop-products" && (
        <ProfileShopProductsTab
          shopProducts={shopProducts}
          loadingShopProducts={loadingShopProducts}
          shopProductsError={shopProductsError}
        />
      )}

      {activeTab === "posts" && <ProfilePostsTab userPosts={userPosts} />}

      {activeTab === "saved-posts" && (
        <ProfileSavedPostsTab
          savedPosts={savedPosts}
          loadingSavedPosts={loadingSavedPosts}
          savedPostsError={savedPostsError}
          onReload={loadSavedPosts}
          onUnsavePost={handleUnsavePost}
        />
      )}

      {activeTab === "saved-outfits" && (
        <ProfileSavedOutfitsTab
          savedOutfits={savedOutfits}
          loadingSavedOutfits={loadingSavedOutfits}
          savedOutfitsError={savedOutfitsError}
          renamingOutfitId={renamingOutfitId}
          renameText={renameText}
          savingRename={savingRename}
          setRenamingOutfitId={setRenamingOutfitId}
          setRenameText={setRenameText}
          onReload={loadSavedOutfits}
          onRenameSubmit={handleRenameSubmit}
          onDeleteSavedOutfit={handleDeleteSavedOutfit}
          bodyShape={fashionDraft?.bodyShape || "hourglass"}
          onOutfitUpdated={(updated) => {
            setSavedOutfits((prev) =>
              prev.map((o) =>
                o.id === updated.id
                  ? { ...o, name: updated.name, notes: updated.notes }
                  : o,
              ),
            );
            setMessage("Đã cập nhật outfit thành công.");
          }}
        />
      )}

      {activeTab === "history" && (
        <ProfileHistoryTab
          historyItems={historyItems}
          loadingHistory={loadingHistory}
          historyError={historyError}
          selectedHistoryDetail={selectedHistoryDetail}
          loadingDetail={loadingDetail}
          setSelectedHistoryDetail={setSelectedHistoryDetail}
          onReload={loadHistory}
          onViewDetail={handleViewHistoryDetail}
          formatDate={formatDate}
        />
      )}

      {activeTab === "style" && (
        <ProfileStyleTab
          draft={draft}
          fashionDraft={fashionDraft}
          fashionStyles={realAccount
            ? (styleData.options ?? []).map(({ displayName }) => ({ value: displayName, label: displayName }))
            : mockFashionStyles}
          fashionOccasions={realAccount
            ? (occasionData.options ?? []).map(({ code, displayName }) => ({ value: code, label: displayName }))
            : mockFashionOccasions}
          masterDataError={styleData.error || occasionData.error}
          focusedBudgetField={focusedBudgetField}
          setFocusedBudgetField={setFocusedBudgetField}
          setFashionField={setFashionField}
          toggleFashionStyle={toggleFashionStyle}
          toggleOccasion={toggleOccasion}
          saveFashionProfile={saveFashionProfile}
          saving={saving}
          fashionDirty={fashionDirty}
          formatDate={formatDate}
        />
      )}

      {activeTab === "personal" && (
        <ProfilePersonalTab
          draft={draft}
          setField={setField}
          saveProfile={saveProfile}
          saving={saving}
          dirty={dirty}
          readingAvatar={readingAvatar}
        />
      )}

      {activeTab === "privacy" && (
        <ProfilePrivacyTab
          draft={draft}
          verified={verified}
          security={security}
          session={session}
          sessions={sessions}
          openModal={openModal}
          downloadProfile={downloadProfile}
          formatDate={formatDate}
        />
      )}

      <ProfileFollowModal
        followModal={followModal}
        followers={followers}
        following={following}
        session={session}
        onClose={() => setFollowModal(null)}
      />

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

      <ProfileAvatarLightbox
        open={avatarPreviewOpen}
        avatar={draft.avatar}
        name={draft.name}
        onClose={() => setAvatarPreviewOpen(false)}
      />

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
