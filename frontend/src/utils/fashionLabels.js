const STYLE_MAP = {
  minimalist: "Tối giản",
  "smart casual": "Thanh lịch thường ngày",
  "smart-casual": "Thanh lịch thường ngày",
  streetwear: "Đường phố",
  vintage: "Hoài cổ",
  feminine: "Nữ tính",
  sporty: "Thể thao",
  classic: "Cổ điển",
  casual: "Thường ngày",
  office: "Công sở",
};

const OCCASION_MAP = {
  work: "Đi làm",
  casual: "Đi chơi",
  event: "Sự kiện",
  travel: "Du lịch",
  formal: "Trang trọng",
};

export function formatStyleLabel(value) {
  if (!value || typeof value !== "string") return "";
  return STYLE_MAP[value.trim().toLowerCase()] || value;
}

export function formatOccasionLabel(value) {
  if (!value || typeof value !== "string") return "";
  return OCCASION_MAP[value.trim().toLowerCase()] || value;
}
