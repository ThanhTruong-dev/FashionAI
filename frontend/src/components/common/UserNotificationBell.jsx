import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Bell, CheckCheck, Heart, MessageCircle, Sparkles, UserPlus } from "lucide-react";
import { useAuth } from "../../hooks/useAuth";
import {
  emptyImage,
  getMyNotifications,
  normalizeImageUrl,
} from "../../services/communityService";
import getCommentTime from "../../utils/getCommentTime";
import { readJsonStorage, writeJsonStorage } from "../../utils/storage";

const focusClass =
  "focus-visible:outline-2 focus-visible:outline-[#e7d2b8] focus-visible:outline-offset-4";

function readStorageKey(session) {
  const uid = session?.accountId || session?.id || session?.userId || "anon";
  return `fashionai_user_notif_read_v1_${uid}`;
}

function loadReadState(key) {
  const parsed = readJsonStorage(key);
  if (!parsed) return { readBeforeMs: 0, readIds: [] };
  return {
    readBeforeMs: Number(parsed?.readBeforeMs) || 0,
    readIds: Array.isArray(parsed?.readIds) ? parsed.readIds.slice(-100) : [],
  };
}

function saveReadState(key, state) {
  writeJsonStorage(key, {
    readBeforeMs: state.readBeforeMs || 0,
    readIds: (state.readIds || []).slice(-100),
  });
}

function TypeBadge({ type }) {
  if (type === "like") {
    return (
      <span className="grid size-4 place-items-center rounded-full bg-rose-500 text-white shadow-xs">
        <Heart size={9} fill="currentColor" aria-hidden="true" />
      </span>
    );
  }
  if (type === "comment" || type === "reply") {
    return (
      <span className="grid size-4 place-items-center rounded-full bg-indigo-500 text-white shadow-xs">
        <MessageCircle size={9} fill="currentColor" aria-hidden="true" />
      </span>
    );
  }
  if (type === "follow") {
    return (
      <span className="grid size-4 place-items-center rounded-full bg-emerald-600 text-white shadow-xs">
        <UserPlus size={9} aria-hidden="true" />
      </span>
    );
  }
  return (
    <span className="grid size-4 place-items-center rounded-full bg-[#64172b] text-[#e7d2b8] shadow-xs">
      <Sparkles size={9} aria-hidden="true" />
    </span>
  );
}

export default function UserNotificationBell() {
  const { session } = useAuth();
  const navigate = useNavigate();
  const containerRef = useRef(null);
  const storageKey = useMemo(() => readStorageKey(session), [session]);

  const [open, setOpen] = useState(false);
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);
  const [readStateByKey, setReadStateByKey] = useState(() => ({
    key: storageKey,
    value: loadReadState(storageKey),
  }));
  const readState = readStateByKey.key === storageKey ? readStateByKey.value : loadReadState(storageKey);
  const setReadState = useCallback(
    (updater) => {
      setReadStateByKey((prev) => {
        const current = prev.key === storageKey ? prev.value : loadReadState(storageKey);
        const next = typeof updater === "function" ? updater(current) : updater;
        return { key: storageKey, value: next };
      });
    },
    [storageKey],
  );

  const fetchNotifications = useCallback(
    async (signal) => {
      if (!session?.accessToken) {
        setItems([]);
        return;
      }
      try {
        setLoading((prev) => (items.length === 0 ? true : prev));
        const res = await getMyNotifications(25, signal);
        if (signal?.aborted) return;
        setItems(Array.isArray(res?.items) ? res.items : []);
        setFailed(false);
      } catch {
        if (!signal?.aborted) setFailed(true);
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    [session?.accessToken, items.length],
  );

  useEffect(() => {
    if (!session?.accessToken) {
      const clearTimer = window.setTimeout(() => setItems([]), 0);
      return () => window.clearTimeout(clearTimer);
    }
    const controller = new AbortController();
    let inFlight = false;

    async function load() {
      if (inFlight || controller.signal.aborted || document.visibilityState === "hidden") return;
      inFlight = true;
      try {
        const res = await getMyNotifications(25, controller.signal);
        if (!controller.signal.aborted) {
          setItems(Array.isArray(res?.items) ? res.items : []);
          setFailed(false);
        }
      } catch {
        if (!controller.signal.aborted) setFailed(true);
      } finally {
        inFlight = false;
      }
    }

    load();
    const timer = window.setInterval(load, 25000);
    window.addEventListener("focus", load);
    return () => {
      controller.abort();
      window.clearInterval(timer);
      window.removeEventListener("focus", load);
    };
  }, [session?.accessToken]);

  useEffect(() => {
    if (!open) return undefined;
    function onPointerDown(event) {
      if (!containerRef.current?.contains(event.target)) setOpen(false);
    }
    function onKeyDown(event) {
      if (event.key === "Escape") setOpen(false);
    }
    document.addEventListener("pointerdown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("pointerdown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  const isUnread = useCallback(
    (item) => {
      if (!item) return false;
      if (readState.readIds.includes(item.id)) return false;
      const createdMs = new Date(item.createdAt).getTime();
      if (!Number.isFinite(createdMs)) return false;
      return createdMs > (readState.readBeforeMs || 0);
    },
    [readState],
  );

  const unreadCount = useMemo(
    () => items.reduce((count, item) => count + (isUnread(item) ? 1 : 0), 0),
    [items, isUnread],
  );

  function markAllRead() {
    const newestMs = items.reduce(
      (max, item) => Math.max(max, new Date(item.createdAt).getTime() || 0),
      Date.now(),
    );
    const next = { readBeforeMs: Math.max(Date.now(), newestMs), readIds: [] };
    setReadState(next);
    saveReadState(storageKey, next);
  }

  function handleSelectItem(item) {
    if (isUnread(item)) {
      const next = {
        readBeforeMs: readState.readBeforeMs,
        readIds: [...new Set([...readState.readIds, item.id])].slice(-100),
      };
      setReadState(next);
      saveReadState(storageKey, next);
    }
    setOpen(false);
    if (item.targetUrl) navigate(item.targetUrl);
  }

  function toggleOpen() {
    const nextOpen = !open;
    setOpen(nextOpen);
    if (nextOpen && session?.accessToken) {
      fetchNotifications();
    }
  }

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={toggleOpen}
        aria-expanded={open}
        aria-haspopup="dialog"
        aria-label={`Thông báo${unreadCount > 0 ? `: ${unreadCount} chưa đọc` : ""}`}
        className={`relative cursor-pointer rounded-full p-1.5 text-[#faf7f2]/90 transition hover:bg-white/10 hover:text-white ${focusClass}`}
      >
        <Bell size={18} strokeWidth={1.6} aria-hidden="true" />
        {unreadCount > 0 && (
          <span className="absolute -top-0.5 -right-0.5 min-w-[16px] rounded-full bg-[#e7d2b8] px-1 text-center text-[10px] leading-4 font-bold text-[#64172b] shadow-xs">
            {unreadCount > 99 ? "99+" : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <section
          role="dialog"
          aria-label="Danh sách thông báo"
          className="absolute top-full right-0 z-40 mt-3 w-80 max-w-[90vw] overflow-hidden rounded-xl border border-line bg-white text-ink shadow-2xl sm:w-96"
        >
          <div className="flex items-center justify-between border-b border-line px-4 py-3">
            <div className="flex items-center gap-2">
              <h3 className="font-serif text-sm font-bold text-ink">Thông báo</h3>
              {unreadCount > 0 && (
                <span className="rounded-full bg-primary-soft px-2 py-0.5 text-[10px] font-bold text-primary">
                  {unreadCount} mới
                </span>
              )}
            </div>
            {unreadCount > 0 && (
              <button
                type="button"
                onClick={markAllRead}
                className="inline-flex items-center gap-1 text-[11px] font-semibold text-primary hover:underline"
              >
                <CheckCheck size={13} aria-hidden="true" />
                Đánh dấu đã đọc
              </button>
            )}
          </div>

          <div className="max-h-96 divide-y divide-line/60 overflow-y-auto">
            {!session ? (
              <p className="px-4 py-8 text-center text-xs text-muted">
                Đăng nhập để nhận thông báo lượt thích, bình luận, theo dõi và gói AI.
              </p>
            ) : failed && items.length === 0 ? (
              <p className="px-4 py-8 text-center text-xs text-danger">
                Chưa tải được thông báo. Vui lòng thử lại sau.
              </p>
            ) : loading && items.length === 0 ? (
              <p className="px-4 py-8 text-center text-xs text-muted">Đang tải thông báo…</p>
            ) : items.length === 0 ? (
              <div className="px-4 py-10 text-center">
                <Bell size={24} className="mx-auto mb-2 text-muted/50" aria-hidden="true" />
                <p className="text-xs font-medium text-ink">Chưa có thông báo mới</p>
                <p className="mt-1 text-[11px] text-muted">
                  Khi có người thích, bình luận, theo dõi hoặc bạn nạp lượt AI, thông báo sẽ hiện tại đây.
                </p>
              </div>
            ) : (
              items.map((item) => {
                const unread = isUnread(item);
                const isPayment = item.type === "payment";
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => handleSelectItem(item)}
                    className={`flex w-full items-start gap-3 px-4 py-3 text-left transition hover:bg-cream/80 ${
                      unread ? "bg-primary-soft/35" : "bg-white"
                    }`}
                  >
                    <div className="relative mt-0.5 shrink-0">
                      {isPayment ? (
                        <div className="grid size-9 place-items-center rounded-full bg-[#64172b] text-[#e7d2b8]">
                          <Sparkles size={16} aria-hidden="true" />
                        </div>
                      ) : (
                        <img
                          src={item.actorAvatarUrl ? normalizeImageUrl(item.actorAvatarUrl) : emptyImage}
                          alt=""
                          className="size-9 rounded-full border border-line object-cover"
                          onError={(e) => { e.currentTarget.src = emptyImage; }}
                        />
                      )}
                      {!isPayment && (
                        <span className="absolute -right-1 -bottom-1">
                          <TypeBadge type={item.type} />
                        </span>
                      )}
                    </div>

                    <div className="min-w-0 flex-1">
                      <p className={`text-xs leading-snug text-ink ${unread ? "font-semibold" : "font-medium"}`}>
                        {item.title}
                      </p>
                      {item.message && (
                        <p className="mt-0.5 line-clamp-2 text-[11px] text-muted">
                          {item.message}
                        </p>
                      )}
                      <p className="mt-1 text-[10px] font-medium text-primary/80">
                        {getCommentTime(item.createdAt)}
                      </p>
                    </div>

                    {unread && (
                      <span
                        aria-label="Chưa đọc"
                        className="mt-2 size-2 shrink-0 rounded-full bg-primary"
                      />
                    )}
                  </button>
                );
              })
            )}
          </div>
        </section>
      )}
    </div>
  );
}
