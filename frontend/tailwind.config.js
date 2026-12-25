export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#070E0B",
        rail: "#0A130F",
        surface: "#0F1A15",
        "surface-inner": "#13201A",
        "surface-muted": "#111917",
        ink: "#F3EADA",
        "ink-muted": "#9BA398",
        champagne: "#EAD8B7",
        hairline: "rgba(234, 216, 183, 0.14)",
        sage: "#8AB870",
        "sage-soft": "#132318",
        ember: "#E6A44C",
        "ember-hover": "#F0B562",
        // Legacy aliases kept mapped so no neon-lime remains anywhere
        volt: "#8AB870",
        "volt-hover": "#9AC681",
        amber: "#E6A44C",
        danger: "#E57368",
      },
      fontFamily: {
        sans: ["Inter", "Noto Sans Tamil", "system-ui", "sans-serif"],
        serif: ['"Cormorant Garamond"', '"Noto Sans Tamil"', "Georgia", "serif"],
      },
    },
  },
  plugins: [],
};
