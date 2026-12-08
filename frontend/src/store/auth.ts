import { create } from "zustand";

// The access token lives in memory only; the refresh token is an httpOnly cookie (section 16).
type AuthState = {
  accessToken: string | null;
  accountId: string | null;
  setToken: (t: string | null) => void;
  setAccount: (id: string | null) => void;
};

export const useAuth = create<AuthState>((set) => ({
  accessToken: null,
  accountId: null,
  setToken: (accessToken) => set({ accessToken }),
  setAccount: (accountId) => set({ accountId }),
}));
