import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import path from "path";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./vitest.setup.ts"],
    css: false,
  },
  resolve: {
    alias: [
      { find: "@", replacement: path.resolve(__dirname, ".") },
      // CSS subpaths aliased first (most specific wins)
      {
        find: "leaflet/dist/leaflet.css",
        replacement: path.resolve(__dirname, "__mocks__/empty.css"),
      },
      {
        find: "leaflet-draw/dist/leaflet.draw.css",
        replacement: path.resolve(__dirname, "__mocks__/empty.css"),
      },
      // Exact package mocks (regex prevents prefix-matching subpaths)
      {
        find: /^leaflet-draw$/,
        replacement: path.resolve(__dirname, "__mocks__/leaflet-draw.ts"),
      },
      {
        find: /^leaflet$/,
        replacement: path.resolve(__dirname, "__mocks__/leaflet.ts"),
      },
      {
        find: /^react-leaflet$/,
        replacement: path.resolve(__dirname, "__mocks__/react-leaflet.tsx"),
      },
      {
        find: /^recharts$/,
        replacement: path.resolve(__dirname, "__mocks__/recharts.tsx"),
      },
    ],
  },
});
