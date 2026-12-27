import { create } from "zustand";
import { authApi } from "../api/auth";

export const useAuthStore = create((set) => ({
  user: JSON.parse(localStorage.getItem("dm_user") || "null"),
  accessToken: localStorage.getItem("dm_access_token") || null,
  loading: false,
  error: null,

  login: async (email, password) => {
    set({ loading: true, error: null });
    try {
      const data = await authApi.login({ email, password });
      localStorage.setItem("dm_access_token", data.access_token);
      localStorage.setItem("dm_refresh_token", data.refresh_token);
      localStorage.setItem("dm_user", JSON.stringify(data.user));
      set({ user: data.user, accessToken: data.access_token, loading: false });
      return data;
    } catch (err) {
      set({ error: err.message, loading: false });
      throw err;
    }
  },

  registerOrg: async (payload) => {
    set({ loading: true, error: null });
    try {
      const data = await authApi.register(payload);
      localStorage.setItem("dm_access_token", data.access_token);
      localStorage.setItem("dm_refresh_token", data.refresh_token);
      localStorage.setItem("dm_user", JSON.stringify(data.user));
      set({ user: data.user, accessToken: data.access_token, loading: false });
      return data;
    } catch (err) {
      set({ error: err.message, loading: false });
      throw err;
    }
  },

  logout: () => {
    localStorage.removeItem("dm_access_token");
    localStorage.removeItem("dm_refresh_token");
    localStorage.removeItem("dm_user");
    set({ user: null, accessToken: null, error: null });
  },
}));
