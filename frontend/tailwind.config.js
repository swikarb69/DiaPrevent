/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          50: "#effaf8",
          100: "#d6f2ec",
          200: "#aee4da",
          300: "#7dd3c5",
          400: "#3bb8a8",
          500: "#14877c",
          600: "#0f6b63",
          700: "#0d554f",
          800: "#0c423e",
          900: "#093330",
          950: "#04201e",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "Segoe UI", "Roboto", "sans-serif"],
      },
    },
  },
  plugins: [],
};
