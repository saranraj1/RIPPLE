export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#080C0B",
        rail: "#0B100F",
        surface: "#101715",
        "surface-inner": "#141D1A",
        "surface-muted": "#13181A",
        ink: "#F2F6F4",
        "ink-muted": "#8C9A94",
        volt: "#C6F94A",
        "volt-hover": "#D4FF66",
        amber: "#F5B041",
        danger: "#F87171",
      },
      fontFamily: {
        sans: ["Inter", "Noto Sans Tamil", "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
