import type { Config } from "tailwindcss"

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        primary: {
          50: "#fef7ee",
          100: "#fdedd6",
          200: "#fad7ac",
          300: "#f6ba7b",
          400: "#f19143",
          500: "#ed7019",
          600: "#de5711",
          700: "#b84010",
          800: "#933413",
          900: "#772d13",
        },
      },
    },
  },
  plugins: [],
}
export default config