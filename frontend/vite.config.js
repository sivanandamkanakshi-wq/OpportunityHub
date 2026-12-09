import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const projectRoot = dirname(fileURLToPath(import.meta.url));

export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:5000",
        changeOrigin: true
      }
    }
  },
  preview: {
    host: "127.0.0.1",
    port: 4173,
    strictPort: true
  },
  build: {
    rollupOptions: {
      input: {
        index: resolve(projectRoot, "index.html"),
        about: resolve(projectRoot, "about.html"),
        contact: resolve(projectRoot, "contact.html"),
        studentLogin: resolve(projectRoot, "student-login.html"),
        studentRegistration: resolve(projectRoot, "student-registration.html"),
        studentDashboard: resolve(projectRoot, "student-dashboard.html"),
        adminLogin: resolve(projectRoot, "admin-login.html"),
        adminDashboard: resolve(projectRoot, "admin-dashboard.html")
      }
    }
  }
});
