export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#F8F9F7",
        surface: "#FFFFFF",
        "surface-muted": "#F1F3F0",
        ink: "#141816",
        "ink-muted": "#5B6660",
        accent: "#0F766E",
        "accent-soft": "#E6F4F1",
        border: "#E2E6E3",
      },
      fontFamily: {
        sans: ["Inter", "Noto Sans Tamil", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
