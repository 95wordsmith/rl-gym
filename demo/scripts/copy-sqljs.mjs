// sql.js runs SQLite in the browser; its WebAssembly file is served from /public.
import { copyFileSync, mkdirSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";

const require = createRequire(import.meta.url);
const dist = dirname(require.resolve("sql.js/dist/sql-wasm.js"));
mkdirSync("public", { recursive: true });
copyFileSync(join(dist, "sql-wasm.wasm"), join("public", "sql-wasm.wasm"));
console.log("copied sql-wasm.wasm to public/");
