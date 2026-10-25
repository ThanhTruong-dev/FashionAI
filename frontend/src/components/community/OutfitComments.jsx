import { useState } from "react";

export default function OutfitComments({
  comments,
  totalComments,
  onSubmit,
}) {
  const [text, setText] = useState("");
  const [error, setError] = useState("");

  function submitComment(event) {
    event.preventDefault();
    const content = text.trim();
    if (!content) {
      setError("Vui lòng nhập nội dung bình luận.");
      return;
    }
    if (content.length > 500) {
      setError("Bình luận không được vượt quá 500 ký tự.");
      return;
    }
    onSubmit(content);
    setText("");
    setError("");
  }

  return (
    <section
      id="comments"
      className="mt-5 rounded-lg border border-line bg-white p-4 sm:p-5"
    >
      <h2 className="text-sm font-semibold">
        Bình luận <span className="text-muted">({totalComments})</span>
      </h2>
      <form onSubmit={submitComment} className="mt-4">
        <div className="flex items-start gap-2.5">
          <span className="grid size-9 shrink-0 place-items-center rounded-full bg-primary-soft text-xs font-semibold text-primary">
            M
          </span>
          <label className="min-w-0 flex-1">
            <span className="sr-only">Viết bình luận</span>
            <textarea
              value={text}
              onChange={(event) => setText(event.target.value)}
              onKeyDown={(event) => {
                if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
                  event.preventDefault();
                  event.currentTarget.form.requestSubmit();
                }
              }}
              maxLength={500}
              rows={2}
              placeholder="Chia sẻ suy nghĩ của bạn..."
              className="w-full resize-y rounded-md border border-line px-3 py-2.5 text-sm leading-5 outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft"
            />
          </label>
        </div>
        <div className="mt-2 flex flex-wrap items-center justify-between gap-2 pl-11">
          <span className="text-[11px] text-muted">
            {text.length}/500 · Ctrl+Enter để gửi
          </span>
          <button
            type="submit"
            disabled={!text.trim()}
            className="rounded-md bg-primary px-3 py-2 text-xs font-medium text-white hover:opacity-90 focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2 disabled:cursor-not-allowed disabled:opacity-50"
          >
            Gửi bình luận
          </button>
        </div>
        {error && (
          <p className="mt-2 pl-11 text-xs text-danger" role="alert">
            {error}
          </p>
        )}
      </form>

      <ul className="mt-5 divide-y divide-divider">
        {comments.map((comment) => (
          <li key={comment.id} className="flex gap-2.5 py-4 first:pt-0">
            <span className="grid size-8 shrink-0 place-items-center rounded-full bg-neutral-soft text-[10px] font-semibold text-neutral">
              {comment.initials}
            </span>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
                <p className="text-xs font-semibold">{comment.author}</p>
                <time className="text-[10px] text-muted">{comment.postedLabel}</time>
              </div>
              <p className="mt-1 whitespace-pre-wrap break-words text-xs leading-5 text-neutral">
                {comment.text}
              </p>
            </div>
          </li>
        ))}
        {comments.length === 0 && (
          <li className="py-5 text-center text-xs text-muted">
            Chưa có bình luận. Hãy là người đầu tiên chia sẻ cảm nhận.
          </li>
        )}
      </ul>
    </section>
  );
}
