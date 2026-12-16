import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/lib/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        canvas: "#F4F8FA",
        surface: "#FFFFFF",
        brand: {
          primary: "#0F766E",
          hover: "#115E59",
          soft: "#CCFBF1",
        },
        ink: {
          primary: "#0F172A",
          muted: "#475569",
        },
        status: {
          "ideal-fg": "#15803D",
          "ideal-bg": "#DCFCE7",
          "compromise-fg": "#B45309",
          "compromise-bg": "#FEF3C7",
          "caution-fg": "#B91C1C",
          "caution-bg": "#FEE2E2",
          "neutral-fg": "#334155",
          "neutral-bg": "#E2E8F0",
        },
        freshness: {
          "warn-fg": "#92400E",
          "warn-bg": "#FEF9C3",
        },
      },
      fontFamily: {
        sans: [
          "Plus Jakarta Sans",
          "Inter",
          "ui-sans-serif",
          "system-ui",
          "-apple-system",
          "Segoe UI",
          "Roboto",
          "sans-serif",
        ],
      },
    },
  },
  plugins: [],
};

export default config;
