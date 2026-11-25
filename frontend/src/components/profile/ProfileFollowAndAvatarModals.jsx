import { Link } from "react-router-dom";
import { X } from "lucide-react";
import { emptyImage, isCurrentUserId, normalizeImageUrl } from "../../services/communityService";

export function ProfileFollowModal({
  followModal,
  followers,
  following,
  session,
  onClose,
}) {
  if (!followModal) return null;
  const list = followModal === "followers" ? followers : following;
  const emptyText =
    followModal === "followers"
      ? "Chưa có người theo dõi nào."
      : "Chưa theo dõi người dùng nào.";

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      role="presentation"
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div className="w-full max-w-sm rounded-xl bg-white p-5 shadow-2xl">
        <div className="flex items-center justify-between border-b border-line pb-3">
          <h3 className="font-serif text-base font-bold text-ink">
            {followModal === "followers" ? "Người theo dõi" : "Đang theo dõi"}
          </h3>
          <button
            type="button"
            onClick={onClose}
            className="grid size-7 place-items-center rounded-full text-muted hover:bg-neutral-soft hover:text-ink"
          >
            <X size={16} />
          </button>
        </div>

        <div className="mt-3 max-h-80 overflow-y-auto divide-y divide-line/60">
          {list.length === 0 ? (
            <p className="py-8 text-center text-xs text-muted">{emptyText}</p>
          ) : (
            list.map((user) => {
              const uid = user.userId || user.id;
              return (
                <Link
                  key={uid}
                  to={isCurrentUserId(session, uid) ? "/profile" : `/profile/${uid}`}
                  onClick={onClose}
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
  );
}

export function ProfileAvatarLightbox({ open, avatar, name, onClose }) {
  if (!open || !avatar) return null;

  return (
    <div
      className="fixed inset-0 z-[60] grid place-items-center bg-black/80 p-4"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-label={`Ảnh đại diện ${name}`}
        className="relative"
      >
        <button
          type="button"
          onClick={onClose}
          aria-label="Đóng ảnh đại diện"
          className="absolute -top-3 -right-3 grid size-9 place-items-center rounded-full bg-white text-ink shadow-lg hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary"
        >
          <X size={18} aria-hidden="true" />
        </button>
        <img
          src={avatar}
          alt={`Ảnh đại diện ${name}`}
          className="max-h-[85vh] max-w-[90vw] rounded-lg object-contain shadow-2xl"
          onError={(event) => { event.currentTarget.src = emptyImage; }}
        />
      </section>
    </div>
  );
}
