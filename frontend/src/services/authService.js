import api from "./api";
export const loginAccount = async (data) => (await api.post("/auth/login", { email: data.email.trim(), password: data.password, rememberMe: Boolean(data.remember) })).data;
export const loginWithGoogle = async (idToken) => (await api.post("/auth/google", { idToken })).data;
export const loginWithFacebook = async (accessToken) => (await api.post("/auth/facebook", { accessToken })).data;
export const registerAccount = async (form) => (await api.post("/auth/register", { displayName: form.name, username: form.username, email: form.email, password: form.password, confirmPassword: form.confirmPassword, role: form.role === "merchant" ? "merchant" : form.role === "creator" ? "creator" : "customer", acceptTerms: Boolean(form.terms) })).data;
export const forgotPassword = async (email) => (await api.post("/auth/forgot-password", { email })).data;
export const verifyResetOtp = async (email, otp) => (await api.post("/auth/verify-reset-otp", { email, otp })).data;
export const resetPassword = async (token, newPassword, confirmPassword) => (await api.post("/auth/reset-password", { token, newPassword, confirmPassword })).data;
