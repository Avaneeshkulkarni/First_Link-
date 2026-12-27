/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        command: {
          bg: "#0b1120",
          surface: "#111827",
          border: "#1f2937",
          accent: "#2563eb",
        },
      },
    },
  },
  plugins: [],
};
