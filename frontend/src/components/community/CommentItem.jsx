import { useState } from "react";
import { Heart, Send } from "lucide-react";
import Input from "../common/Input";
import Button from "../common/Button";
import { emptyImage } from "../../services/communityService";
import getCommentTime from "../../utils/getCommentTime";

export default function CommentItem({
  comment,
  creators,
  likedCommentIds,
  toggleCommentLike,
  onReply,
  onReport,
  depth = 0,
}) {
  const [replying, setReplying] = useState(false);
  const [replyText, setReplyText] = useState("");
  const author = creators.find((creator) => String(creator.id) === String(comment.authorId)) || {
    id: comment.authorId,
    name: comment.authorName || "Người dùng",
    avatar: comment.authorAvatar || emptyImage,
    handle: ""
  };

  function submitReply(event) {
    event.preventDefault();
    const text = replyText.trim();
    if (!text) return;
    onReply(comment.id, text);
    setReplyText("");
    setReplying(false);
  }

  const isLiked = likedCommentIds.includes(comment.id);

  return (
    <article className={depth ? "ml-8 border-l border-line pl-3 sm:ml-10" : ""}>
      <div className="flex items-start gap-2.5 py-3">
        <img
          src={author.avatar || emptyImage}
          alt=""
          className="size-8 shrink-0 rounded-full object-cover"
          loading="lazy"
          onError={(e) => { e.currentTarget.src = emptyImage; }}
        />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
            <p className="text-xs font-semibold text-ink">
              {author.name}
              {author.id === "current-user" && (
                <span className="font-normal text-muted"> · Tác giả</span>
              )}
            </p>
            <time className="text-[10px] text-muted">
              {getCommentTime(comment.createdAt)}
            </time>
          </div>
          <p className="mt-1 whitespace-pre-wrap text-xs leading-5 text-ink">
            {comment.text}
          </p>
          <div className="mt-1.5 flex flex-wrap items-center gap-3 text-[10px]">
            <button
              type="button"
              onClick={() => toggleCommentLike(comment.id)}
              aria-pressed={isLiked}
              aria-label={isLiked ? "Bỏ thích bình luận" : "Thích bình luận"}
              className={`inline-flex items-center gap-1 hover:text-primary ${isLiked ? "font-semibold text-primary" : "text-muted"}`}
            >
              <Heart
                size={12}
                fill={isLiked ? "currentColor" : "none"}
                aria-hidden="true"
              />
              {isLiked ? "Đã thích" : "Thích"}
              {comment.likeCount ? ` · ${comment.likeCount}` : ""}
            </button>
            {!depth && (
              <button
                type="button"
                onClick={() => setReplying((current) => !current)}
                className="text-muted hover:text-primary"
              >
                Trả lời
              </button>
            )}
            <button
              type="button"
              onClick={() => onReport(comment)}
              className="text-muted hover:text-danger"
            >
              Báo cáo
            </button>
          </div>
          {replying && (
            <form
              onSubmit={submitReply}
              className="mt-3 flex items-start gap-2"
            >
              <Input
                label={`Trả lời ${author.name}`}
                placeholder="Viết câu trả lời…"
                value={replyText}
                onChange={(event) => setReplyText(event.target.value)}
                maxLength={500}
              />
              <Button
                type="submit"
                size="sm"
                className="mt-6 shrink-0"
                icon={<Send size={13} aria-hidden="true" />}
                aria-label="Gửi trả lời"
              >
                Gửi
              </Button>
            </form>
          )}
        </div>
      </div>
      {Array.isArray(comment.replies) &&
        comment.replies.map((reply) => (
          <CommentItem
            key={reply.id}
            comment={reply}
            creators={creators}
            likedCommentIds={likedCommentIds}
            toggleCommentLike={toggleCommentLike}
            onReply={onReply}
            onReport={onReport}
            depth={depth + 1}
          />
        ))}
    </article>
  );
}
