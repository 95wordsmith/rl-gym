import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

export default defineConfig([
  ...nextVitals,
  ...nextTs,
  {
    rules: {
      // API payloads are JSON documents defined by the backend contracts (see /schemas); they are typed
      // loosely here on purpose instead of duplicating every contract in TypeScript.
      "@typescript-eslint/no-explicit-any": "off",
    },
  },
  globalIgnores([".next/**", ".next-e2e/**", "out/**", "public/monaco/**", "next-env.d.ts", "playwright-report/**", "test-results/**"]),
]);
