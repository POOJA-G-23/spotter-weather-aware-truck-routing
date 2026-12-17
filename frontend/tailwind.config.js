/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        spotter: {
          navy: "#040d1d",
          navyMid: "#071a36",
          slate: "#1e293b",
          sky: "#0284c7",
          skyBright: "#38bdf8",
          ice: "#eef5fc",
          teal: "#0d9488",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "Segoe UI", "Roboto", "sans-serif"],
        display: ["Plus Jakarta Sans", "Inter", "system-ui", "sans-serif"],
      },
      boxShadow: {
        card: "0 14px 38px -12px rgba(7, 26, 54, 0.16), 0 2px 8px -2px rgba(14, 165, 233, 0.08)",
        "card-hover": "0 18px 46px -12px rgba(7, 26, 54, 0.22), 0 4px 12px -2px rgba(14, 165, 233, 0.14)",
      },
    },
  },
  plugins: [],
};
