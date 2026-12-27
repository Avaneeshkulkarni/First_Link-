import { create } from "zustand";

const getInitialDark = () => {
  const saved = localStorage.getItem("dm_theme");
  if (saved) return saved === "dark";
  return true;
};

export const useThemeStore = create((set) => ({
  isDark: getInitialDark(),
  toggleTheme: () =>
    set((state) => {
      const next = !state.isDark;
      localStorage.setItem("dm_theme", next ? "dark" : "light");
      document.documentElement.classList.toggle("dark", next);
      return { isDark: next };
    }),
  initTheme: () => {
    const dark = getInitialDark();
    document.documentElement.classList.toggle("dark", dark);
  },
}));
