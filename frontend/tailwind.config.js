/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "Menlo", "Monaco", "Consolas", "monospace"],
      },
      colors: {
        surface: {
          base: "#070C17",
          sidebar: "#0A1020",
          card: "#0F172A",
          elevated: "#141E33",
          hover: "#19253E",
          border: "#1E293B",
          borderStrong: "#334155",
        },
        accent: {
          primary: "#38BDF8",
          indigo: "#6366F1",
          glow: "#0EA5E9",
        },
      },
      boxShadow: {
        card: "0 1px 0 0 rgba(255,255,255,0.03) inset, 0 8px 24px -12px rgba(0,0,0,0.65)",
      },
    },
  },
  plugins: [],
};
