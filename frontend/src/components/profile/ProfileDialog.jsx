import Input from "../common/Input";
import Button from "../common/Button";

export default function ProfileDialog({
  live = false,
  saving = false,
  modal,
  modalValues,
  modalError,
  submitModal,
  setModalField,
  onClose,
}) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-ink/40 p-4"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="profile-modal-title"
        className="my-auto w-full max-w-md rounded-lg bg-white p-5 shadow-xl"
      >
        <h2
          id="profile-modal-title"
          className="font-serif text-lg font-bold text-ink"
        >
          {modal === "export" ? "Yêu cầu xuất dữ liệu" : modal === "email"
            ? "Thay đổi email"
            : modal === "password"
              ? "Đổi mật khẩu"
              : modal === "devices"
                ? "Đăng xuất các thiết bị khác?"
                : "Yêu cầu xóa tài khoản?"}
        </h2>
        <form onSubmit={submitModal} className="mt-4 space-y-3">
          {live && ["email", "delete", "export"].includes(modal) && <Input label="Mật khẩu tài khoản" type="password" value={modalValues.currentPassword} onChange={(event) => setModalField("currentPassword", event.target.value)} autoComplete="current-password" />}
          {live && modalError && <p role="alert" className="text-xs text-danger">{modalError}</p>}
          {live && modal === "delete" && <p className="text-xs">Xác nhận gửi yêu cầu xóa tài khoản đến máy chủ.</p>}
          {live && modal === "export" && <p className="text-xs">Gửi yêu cầu xuất dữ liệu. Hệ thống sẽ trả mã yêu cầu và trạng thái xử lý.</p>}
          {modal === "email" && (
            <>
              <p className="text-xs leading-5 text-muted">
                Đây là thay đổi demo. Email mới sẽ được đánh dấu chưa xác minh;
                không có email xác nhận được gửi.
              </p>
              <Input
                label="Email mới"
                type="email"
                value={modalValues.email}
                onChange={(event) => setModalField("email", event.target.value)}
                error={modalError}
                autoComplete="email"
              />
            </>
          )}
          {modal === "password" && (
            <>
              {!live ? (
                <p className="text-xs leading-5 text-muted">
                  Biểu mẫu chỉ kiểm tra dữ liệu và cập nhật mốc thay đổi demo. Mật
                  khẩu máy chủ không thay đổi.
                </p>
              ) : (
                <p className="text-xs leading-5 text-muted">
                  Mật khẩu mới tối thiểu 8 ký tự, bao gồm chữ hoa, chữ thường và chữ số.
                </p>
              )}
              <Input
                label="Mật khẩu hiện tại"
                type="password"
                value={modalValues.currentPassword}
                onChange={(event) =>
                  setModalField("currentPassword", event.target.value)
                }
                autoComplete="current-password"
              />
              <Input
                label="Mật khẩu mới"
                type="password"
                value={modalValues.newPassword}
                onChange={(event) =>
                  setModalField("newPassword", event.target.value)
                }
                autoComplete="new-password"
              />
              <Input
                label="Xác nhận mật khẩu mới"
                type="password"
                value={modalValues.confirmPassword}
                onChange={(event) =>
                  setModalField("confirmPassword", event.target.value)
                }
                autoComplete="new-password"
              />
              {modalError && (
                <p role="alert" className="text-xs text-danger">
                  {modalError}
                </p>
              )}
            </>
          )}
          {modal === "devices" && !live && (
            <p className="text-xs leading-5 text-muted">
              Thao tác sẽ chỉ hiển thị trạng thái mô phỏng. Phiên máy chủ và các
              thiết bị thật không bị tác động.
            </p>
          )}
          {modal === "delete" && !live && (
            <p className="text-xs leading-5 text-muted">
              Đây chỉ là xác nhận demo. Tài khoản và dữ liệu của bạn sẽ không bị
              xóa.
            </p>
          )}
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => onClose()}>
              Hủy
            </Button>
            <Button
              type="submit"
              loading={saving}
              variant={modal === "delete" ? "ghost" : "primary"}
            >
              {modal === "email"
                ? (live ? "Cập nhật email" : "Cập nhật email demo")
                : modal === "password"
                  ? "Đổi mật khẩu"
                  : modal === "devices"
                    ? (live ? "Đăng xuất thiết bị khác" : "Xác nhận mô phỏng")
                    : modal === "export"
                      ? "Gửi yêu cầu xuất"
                      : (live ? "Xác nhận xóa tài khoản" : "Mô phỏng yêu cầu")}
            </Button>
          </div>
        </form>
      </section>
    </div>
  );
}
