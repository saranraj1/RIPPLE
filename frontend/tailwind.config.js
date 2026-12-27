export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#0C0C0B",
        rail: "#111110",
        surface: "#161614",
        "surface-inner": "#20201D",
        "surface-elevated": "#242420",
        "surface-muted": "#131311",
        ink: "#FAF7F2",
        "ink-muted": "#A8A59C",
        champagne: "#FAF7F2",
        hairline: "rgba(250, 247, 242, 0.08)",
        sage: "#84BA6E",
        "sage-soft": "#192615",
        ember: "#E89A3C",
        "ember-hover": "#F2AA50",
        // Legacy aliases kept mapped so no old palette leaks anywhere
        volt: "#84BA6E",
        "volt-hover": "#94C87E",
        amber: "#E89A3C",
        danger: "#E56F65",
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', '"Noto Sans Tamil"', "system-ui", "sans-serif"],
        serif: ['"Plus Jakarta Sans"', '"Noto Sans Tamil"', "system-ui", "sans-serif"],
        display: ['"Plus Jakarta Sans"', '"Noto Sans Tamil"', "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
