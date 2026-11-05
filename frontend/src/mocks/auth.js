import { communityCreators } from "./communityData";
import { mockFashionProfile, styles as fashionStyles } from "./recommend";

/**
 * Mock authentication data — DEMO ONLY.
 * Không phải xác thực thật. Không lưu mật khẩu.
 */

export const MOCK_USERS = [
  {
    id: "user-001",
    email: "demo@fashionai.example",
    // Không lưu mật khẩu thật — chỉ dùng để demo UI
    _demoPassword: "Demo@1234",
    name: "Minh Anh",
    avatar: communityCreators.find((creator) => creator.id === "current-user")?.avatar || null,
    role: "user",
    styleProfile: "Minimalist",
    fashionProfile: { ...mockFashionProfile, styles: [...mockFashionProfile.styles], occasions: [...mockFashionProfile.occasions] },
    joinedAt: "2025-09-01",
    emailVerified: true,
    publicProfile: true,
    weeklyStyleEmail: false,
    bio: "Ít hơn nhưng tốt hơn. Chia sẻ những outfit đi làm tối giản và cảm hứng sống chậm tại Hà Nội.",
    lastPasswordChangedAt: "2026-10-01",
  },
  {
    id: "admin-001",
    email: "admin@fashionai.example",
    // Chỉ dùng cho đăng nhập mô phỏng phía frontend; không phải thông tin production.
    _demoPassword: "Admin@1234",
    name: "Quản trị viên",
    username: "fashionai-admin",
    avatar: null,
    role: "admin",
    styleProfile: "Admin",
    fashionProfile: { ...mockFashionProfile, styles: [...mockFashionProfile.styles], occasions: [...mockFashionProfile.occasions] },
    joinedAt: "2026-10-31",
    emailVerified: true,
    publicProfile: false,
    weeklyStyleEmail: false,
    bio: "Tài khoản quản trị mô phỏng cho giao diện Admin.",
    lastPasswordChangedAt: "2026-10-31",
  },
  {
    id: "user-002",
    email: "user@test.com",
    _demoPassword: "Test@1234",
    name: "Nguyễn Lan",
    avatar: null,
    role: "user",
    styleProfile: "Nữ tính",
    fashionProfile: {
      ...mockFashionProfile,
      style: "Feminine",
      styles: ["Feminine"],
      occasions: ["Đi làm"],
    },
    joinedAt: "2026-01-15",
    emailVerified: true,
    publicProfile: true,
    weeklyStyleEmail: false,
    bio: "Yêu những gam màu dịu dàng và các món đồ dễ phối.",
    lastPasswordChangedAt: "2026-08-15",
  },
];

/** Add a demo account to the in-memory mock store. Credentials are never persisted. */
export function registerDemoUser({ name, username, email, password, role, styleProfile }) {
  const normalizedEmail = email.trim().toLowerCase();
  const normalizedUsername = username.trim().toLowerCase();
  if (MOCK_USERS.some((user) => user.email.toLowerCase() === normalizedEmail)) {
    return { ok: false, field: "email", error: "Email này đã được dùng trong bản demo." };
  }
  if (MOCK_USERS.some((user) => user.username?.toLowerCase() === normalizedUsername)) {
    return { ok: false, field: "username", error: "Tên người dùng này đã được dùng." };
  }

  const registeredStyles = (styleProfile || "").split(", ").map((style) => ({
    Casual: "Smart casual",
    "Nữ tính": "Feminine",
    "Thanh lịch": "Classic",
  })[style] || style).filter((style) => fashionStyles.includes(style)).slice(0, 3);
  const user = {
    id: `demo-${Date.now()}`,
    email: normalizedEmail,
    username: normalizedUsername,
    _demoPassword: password,
    name: name.trim(),
    avatar: null,
    role,
    styleProfile,
    fashionProfile: {
      ...mockFashionProfile,
      styles: registeredStyles.length ? registeredStyles : [...mockFashionProfile.styles],
      style: registeredStyles[0] || mockFashionProfile.style,
      occasions: [...mockFashionProfile.occasions],
    },
    joinedAt: new Date().toISOString().slice(0, 10),
    emailVerified: false,
    publicProfile: true,
    weeklyStyleEmail: false,
    bio: "",
    lastPasswordChangedAt: null,
  };
  MOCK_USERS.push(user);
  return { ok: true, user };
}

/** Update non-sensitive profile fields in the shared in-memory demo user. */
export function updateMockUserProfile(userId, updates) {
  const user = MOCK_USERS.find((item) => item.id === userId);
  if (!user) return null;
  const allowedFields = [
    "name", "username", "bio", "email", "avatar", "emailVerified",
    "publicProfile", "weeklyStyleEmail", "lastPasswordChangedAt", "fashionProfile", "styleProfile",
  ];
  for (const field of allowedFields) {
    if (Object.hasOwn(updates, field)) user[field] = updates[field];
  }
  return user;
}

/** Thông tin profile lưu vào sessionStorage (không nhạy cảm) */
export const SESSION_KEY = "fashionai_demo_session";

export function getDemoSession() {
  try {
    const raw = sessionStorage.getItem(SESSION_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function setDemoSession(user) {
  let previousAvatar = null;
  try { previousAvatar = getDemoSession()?.avatar || null; } catch { /* Storage may be unavailable. */ }
  const avatar = Object.hasOwn(user, "avatar") ? user.avatar : previousAvatar;
  const persistedAvatar = typeof avatar === "string" && (avatar.startsWith("blob:") || (avatar.startsWith("data:") && avatar.length > 300_000))
    ? previousAvatar
    : avatar;
  const safe = {
    id: user.id,
    name: user.name,
    email: user.email,
    avatar: user.avatar ?? avatar,
    role: user.role,
    styleProfile: user.styleProfile,
    username: user.username || "",
    bio: user.bio || "",
    emailVerified: Boolean(user.emailVerified),
    publicProfile: user.publicProfile ?? true,
    weeklyStyleEmail: Boolean(user.weeklyStyleEmail),
    lastPasswordChangedAt: user.lastPasswordChangedAt || null,
    fashionProfile: {
      ...(user.fashionProfile || mockFashionProfile),
      styles: [...(user.fashionProfile?.styles || (user.fashionProfile?.style ? [user.fashionProfile.style] : mockFashionProfile.styles))],
      occasions: [...(user.fashionProfile?.occasions || mockFashionProfile.occasions)],
    },
  };
  sessionStorage.setItem(SESSION_KEY, JSON.stringify({ ...safe, avatar: persistedAvatar }));
  return safe;
}

export function clearDemoSession() {
  sessionStorage.removeItem(SESSION_KEY);
}
