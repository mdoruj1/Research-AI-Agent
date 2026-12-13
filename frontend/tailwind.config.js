/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./app/**/*.{js,ts,jsx,tsx,mdx}", "./components/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        brand: { 50: '#f2f7f7', 100: '#dfeceb', 200: '#bfd9d7', 500: '#3f7f7a', 600: '#2f6763', 700: '#265352', 900: '#163231' },
        ink: { 50: '#f7f7f6', 100: '#efefed', 200: '#ddddd9', 500: '#6f6f68', 700: '#3e3e3a', 900: '#1f1f1d' }
      },
      boxShadow: { panel: '0 1px 2px rgba(0,0,0,0.04), 0 8px 24px rgba(0,0,0,0.04)' }
    },
  },
  plugins: [],
};
