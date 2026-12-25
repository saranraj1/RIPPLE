export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#111110",
        rail: "#141413",
        surface: "#181816",
        "surface-inner": "#22221F",
        "surface-muted": "#151513",
        ink: "#F2F0EC",
        "ink-muted": "#A3A199",
        champagne: "#F2F0EC",
        hairline: "rgba(242, 240, 236, 0.08)",
        sage: "#7FB069",
        "sage-soft": "#1A2616",
        ember: "#E89A3C",
        "ember-hover": "#F0A84E",
        // Legacy aliases kept mapped so no old palette leaks anywhere
        volt: "#7FB069",
        "volt-hover": "#8EC079",
        amber: "#E89A3C",
        danger: "#E06C62",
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
