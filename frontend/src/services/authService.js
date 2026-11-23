import api from "./api";
export const loginAccount = async (data) => (await api.post("/auth/login", { email: data.email.trim(), password: data.password, rememberMe: Boolean(data.remember) })).data;
export const loginWithGoogle = async (idToken) => (await api.post("/auth/google", { idToken })).data;
export const sendRegistrationOtp = async (email, username) => (await api.post("/auth/register/send-otp", { email: email.trim(), username: username?.trim() || undefined })).data;
export const verifyRegistrationOtp = async (email, otp) => (await api.post("/auth/register/verify-otp", { email: email.trim(), otp: otp.trim() })).data;
export const registerAccount = async (form) => (await api.post("/auth/register", { displayName: form.name, username: form.username, email: form.email, password: form.password, confirmPassword: form.confirmPassword, role: form.role === "merchant" ? "merchant" : form.role === "creator" ? "creator" : "customer", acceptTerms: Boolean(form.terms), verificationToken: form.verificationToken || undefined, emailOtp: form.emailOtp || undefined })).data;
export const forgotPassword = async (email) => (await api.post("/auth/forgot-password", { email })).data;
export const verifyResetOtp = async (email, otp) => (await api.post("/auth/verify-reset-otp", { email, otp })).data;
export const resetPassword = async (token, newPassword, confirmPassword) => (await api.post("/auth/reset-password", { token, newPassword, confirmPassword })).data;
