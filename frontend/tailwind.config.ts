import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: { 950: "#07070b", 900: "#0b0b12", 800: "#11111b", 700: "#181825", 600: "#232336" },
        accent: { DEFAULT: "#7c5cff", soft: "#a78bfa", cyan: "#22d3ee" },
      },
      boxShadow: { glow: "0 0 40px -10px rgba(124,92,255,0.45)" },
      keyframes: { pulseDot: { "0%,100%": { opacity: "1" }, "50%": { opacity: "0.35" } } },
      animation: { pulseDot: "pulseDot 1.2s ease-in-out infinite" },
    },
  },
  plugins: [],
};
export default config;
