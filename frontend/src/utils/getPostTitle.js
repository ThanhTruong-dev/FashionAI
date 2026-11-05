export default function getPostTitle(caption) {
  const firstLine = caption
    .trim()
    .split(/\n|[.!?]/, 1)[0]
    .trim();
  if (!firstLine) return "Một outfit, một câu chuyện";
  return firstLine.length > 78 ? `${firstLine.slice(0, 75)}…` : firstLine;
}
