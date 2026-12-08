import axios, { AxiosError, InternalAxiosRequestConfig } from "axios";
import { useAuth } from "@/store/auth";

export type ApiError = { code: string; message: string; details: Record<string, unknown> };

export const api = axios.create({ baseURL: "/api/v1", withCredentials: true });

api.interceptors.request.use((cfg) => {
  const { accessToken, accountId } = useAuth.getState();
  if (accessToken) cfg.headers.Authorization = `Bearer ${accessToken}`;
  if (accountId) cfg.headers["X-Account-Id"] = accountId;
  return cfg;
});

let refreshing: Promise<string> | null = null;

api.interceptors.response.use(
  (r) => r,
  async (err: AxiosError) => {
    const orig = err.config as (InternalAxiosRequestConfig & { _retry?: boolean }) | undefined;
    if (err.response?.status === 401 && orig && !orig._retry && !orig.url?.includes("/auth/")) {
      orig._retry = true;
      refreshing ??= axios
        .post("/api/v1/auth/refresh", {}, { withCredentials: true })
        .then((r) => r.data.access_token as string)
        .finally(() => {
          refreshing = null;
        });
      try {
        const token = await refreshing;
        useAuth.getState().setToken(token);
        orig.headers.Authorization = `Bearer ${token}`;
        return api(orig);
      } catch {
        useAuth.getState().setToken(null);
      }
    }
    return Promise.reject(err);
  },
);

export function errorMessage(err: unknown): string {
  const data = (err as AxiosError<ApiError>)?.response?.data;
  return data?.message ?? "Something went wrong. Please try again.";
}
