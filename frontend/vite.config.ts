import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: { "^/reports/(parking|cottage|toilets)\\.pdf$": "http://127.0.0.1:8000",
      "/recommend": "http://127.0.0.1:8000",
      "/assess": "http://127.0.0.1:8000" },
  },
});
