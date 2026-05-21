/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{vue,js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        panel: "#101826",
        panelSoft: "#182335",
        accent: "#38bdf8",
        accentWarm: "#f59e0b",
      },
      boxShadow: {
        panel: "0 24px 60px rgba(15, 23, 42, 0.35)",
      },
    },
  },
  plugins: [],
};

