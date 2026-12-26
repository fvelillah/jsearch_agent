/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        background: "#090d16",
        surface: "#111726",
        surfaceBorder: "#1e293b",
        accent: "#38bdf8",
      },
    },
  },
  plugins: [],
}

