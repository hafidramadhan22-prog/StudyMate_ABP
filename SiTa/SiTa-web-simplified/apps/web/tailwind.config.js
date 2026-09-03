/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        primary: "#D32F2F",
        "primary-soft": "#F8BBD0",
        ink: "#000000",
        muted: "#616161",
        line: "#BDBDBD",
      },
      boxShadow: {
        soft: "0 12px 30px rgba(0, 0, 0, 0.06)",
      },
    },
  },
  plugins: [],
};
