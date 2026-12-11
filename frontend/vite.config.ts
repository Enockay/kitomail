import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import path from "node:path";

export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "@": path.resolve(__dirname, "src") } },
  build: {
    rollupOptions: {
      // index.html is the app (app.kitomailer.com); home.html and docs.html are kitomailer.com and kitomailer.com/docs,
      // pre-rendered afterwards.
      input: {
        index: path.resolve(__dirname, "index.html"),
        home: path.resolve(__dirname, "home.html"),
        docs: path.resolve(__dirname, "docs.html"),
      },
    },
  },
  server: {
    port: 5173,
    proxy: { "/api": "http://localhost:8000" },
  },
});
