import { initialModerationItems } from "../mocks/moderation";

let moderationItems = initialModerationItems.map((item) => ({
  ...item,
  products: item.products.map((product) => ({ ...product })),
  moderationHistory: [...item.moderationHistory],
}));

const waitForDemo = () =>
  new Promise((resolve) => window.setTimeout(resolve, 180));

export async function getModerationItems() {
  await waitForDemo();
  return moderationItems.map((item) => ({
    ...item,
    moderationHistory: [...item.moderationHistory],
  }));
}

export async function updateModerationItem(id, action, note) {
  await waitForDemo();
  const itemIndex = moderationItems.findIndex((item) => item.id === id);
  if (itemIndex === -1) throw new Error("Không tìm thấy nội dung cần xử lý.");

  const statuses = {
    approve: "approved",
    reject: "rejected",
    requestChanges: "review",
  };
  if (!statuses[action]) throw new Error("Hành động kiểm duyệt không hợp lệ.");

  const nextStatus = statuses[action];
  const actionLabels = {
    approve: "Đã duyệt",
    reject: "Đã từ chối",
    requestChanges: "Yêu cầu chỉnh sửa",
  };
  const now = new Date();
  const timestamp = `${String(now.getDate()).padStart(2, "0")}/${String(
    now.getMonth() + 1,
  ).padStart(2, "0")} · ${String(now.getHours()).padStart(2, "0")}:${String(
    now.getMinutes(),
  ).padStart(2, "0")}`;
  const updatedItem = {
    ...moderationItems[itemIndex],
    status: nextStatus,
    moderator: "Quản trị viên (demo)",
    moderationNote: note.trim(),
    actionTime: timestamp,
    moderationHistory: [
      ...moderationItems[itemIndex].moderationHistory,
      {
        action: actionLabels[action],
        moderator: "Quản trị viên (demo)",
        time: timestamp,
        note: note.trim(),
      },
    ],
  };
  moderationItems = moderationItems.map((item, index) =>
    index === itemIndex ? updatedItem : item,
  );
  return { ...updatedItem };
}

export async function resolveModerationReport(id) {
  await waitForDemo();
  const itemIndex = moderationItems.findIndex((item) => item.id === id);
  if (itemIndex === -1) throw new Error("Không tìm thấy báo cáo cần xử lý.");
  const item = moderationItems[itemIndex];
  const updatedItem = {
    ...item,
    reportResolved: true,
    moderationHistory: [
      ...item.moderationHistory,
      {
        action: "Đã xử lý báo cáo",
        moderator: "Quản trị viên (demo)",
        time: "Vừa xong",
        note: item.reportReason,
      },
    ],
  };
  moderationItems = moderationItems.map((current, index) =>
    index === itemIndex ? updatedItem : current,
  );
  return { ...updatedItem };
}
