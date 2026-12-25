import type { Config } from "tailwindcss"

const config: Config = {
  darkMode: "class",
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
      colors: {
        primary: {
          50: "#fff6ed",
          100: "#ffebd4",
          200: "#ffd3a8",
          300: "#ffb370",
          400: "#ff8838",
          500: "#f96316",
          600: "#ea490c",
          700: "#c2350c",
          800: "#9a2c12",
          900: "#7c2712",
        },
      },
      boxShadow: {
        soft: "0 2px 12px -2px rgba(15, 23, 42, 0.06), 0 1px 4px -1px rgba(15, 23, 42, 0.04)",
        card: "0 8px 30px -12px rgba(15, 23, 42, 0.12)",
        glow: "0 8px 24px -6px rgba(249, 99, 22, 0.4)",
      },
    },
  },
  plugins: [],
}
export default config
