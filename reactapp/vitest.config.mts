import path from "node:path";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Tests du front : composants rendus dans jsdom, sans navigateur ni appel réseau.
export default defineConfig({
  plugins: [react()],
  resolve: {
    // Même alias que tsconfig.json ("@/*" → racine de reactapp)
    alias: { "@": path.resolve(import.meta.dirname) },
  },
  test: {
    environment: "jsdom",
    // Un environnement jsdom par processus au lieu d'un par fichier : la suite passe d'environ 40 s à 20 s.
    // Chaque fichier garde son propre contexte (mocks et modules ne se mélangent pas).
    pool: "vmThreads",
    setupFiles: ["./vitest.setup.ts"],
    include: ["**/*.test.{ts,tsx}"],
    exclude: ["node_modules/**", ".next/**"],
  },
});
