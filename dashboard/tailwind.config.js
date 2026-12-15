/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        floor: {
          bg: "#090b0e",
          panel: "#11151c",
          elevated: "#171c25",
          border: "#252d3a",
          muted: "#8b97a8",
        },
        andon: {
          amber: "#f59e0b",
          amberBright: "#fbbf24",
          red: "#dc2626",
          redDeep: "#7f1d1d",
          green: "#10b981",
          greenDeep: "#064e3b",
        },
      },
      fontFamily: {
        sans: [
          "IBM Plex Sans",
          "Inter",
          "-apple-system",
          "BlinkMacSystemFont",
          "Segoe UI",
          "Roboto",
          "sans-serif",
        ],
        mono: [
          "JetBrains Mono",
          "IBM Plex Mono",
          "Fira Code",
          "ui-monospace",
          "SFMono-Regular",
          "Menlo",
          "Monaco",
          "Consolas",
          "monospace",
        ],
      },
      keyframes: {
        survivorPulse: {
          "0%, 100%": {
            boxShadow: "0 0 0 0 rgba(245, 158, 11, 0.45)",
            borderColor: "rgba(245, 158, 11, 0.9)",
          },
          "50%": {
            boxShadow: "0 0 14px 2px rgba(245, 158, 11, 0.25)",
            borderColor: "rgba(251, 191, 36, 1)",
          },
        },
      },
      animation: {
        "survivor-pulse": "survivorPulse 1.8s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};
