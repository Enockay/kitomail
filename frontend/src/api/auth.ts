import { api } from "./client";
import type { Schema } from "./schema";

export type TokenOut = Schema<"TokenOut">;
export type Me = Schema<"MeOut">;

export const authApi = {
  register: (b: Schema<"RegisterIn">) => api.post<TokenOut>("/auth/register", b).then((r) => r.data),
  login: (b: Schema<"LoginIn">) => api.post<TokenOut>("/auth/login", b).then((r) => r.data),
  refresh: () => api.post<TokenOut>("/auth/refresh").then((r) => r.data),
  logout: () => api.post("/auth/logout"),
  verifyEmail: (token: string) => api.post("/auth/verify-email", { token }),
  resendVerification: () => api.post("/auth/resend-verification"),
  forgotPassword: (email: string) => api.post("/auth/forgot-password", { email }),
  resetPassword: (token: string, password: string) => api.post("/auth/reset-password", { token, password }),
  me: () => api.get<Me>("/me").then((r) => r.data),
};
