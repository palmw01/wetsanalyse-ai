import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

// Draait deze run met dekking (`--coverage`, de poort)? De instrumentatie van v8 maakt rekenwerk tot tien keer trager;
// een tijdgrens in een test (de layout van de hele graaf) leest `VITEST_DEKKING` om dat niet als terugval te zien.
const metDekking = process.argv.some((a) => a === "--coverage" || a.startsWith("--coverage."));

// Logica-tests (node-env, geen DOM): de dragende, framework-onafhankelijke helpers.
// De "@/"-alias spiegelt tsconfig.paths zodat imports identiek zijn aan de app.
export default defineConfig({
  resolve: {
    alias: [
      { find: /^@\/(.*)$/, replacement: fileURLToPath(new URL("./$1", import.meta.url)) },
      // `server-only` gooit buiten een server-bundel; in de node-tests stubben we het naar een no-op
      // zodat server-only helpers (bv. lib/logger.ts) getest kunnen worden.
      { find: /^server-only$/, replacement: fileURLToPath(new URL("./test/stub-empty.ts", import.meta.url)) },
      // next-auth importeert deze zonder extensie, wat buiten een Next-bundel niet resolvet.
      // `proxy.gate.test.ts` draait de echte `proxy.ts`, en die laadt next-auth.
      { find: /^next\/(server|headers|navigation)$/, replacement: "next/$1.js" },
    ],
  },
  test: {
    environment: "node",
    include: ["**/*.test.ts"],
    exclude: ["node_modules", ".next"],
    server: { deps: { inline: ["next-auth"] } },
    env: metDekking ? { VITEST_DEKKING: "1" } : {},
    // Alleen met `--coverage` (de poort): de dekking voor het kwaliteitsrapport (scripts/kwaliteit.py, de JSON) en voor
    // SonarQube Cloud (scripts/sonar_dekking.py, de LCOV).
    coverage: {
      provider: "v8",
      reporter: ["json", "lcovonly"],
      reportsDirectory: "coverage",
      // De preloads van de browserregressie (`../scripts/browserdekking.mjs`, `browsertoegankelijkheid.mjs`) staan buiten de frontend, maar draait in diens
      // node_modules en heeft zijn test hier (`lib/browserdekking.test.ts`).
      allowExternal: true,
      // Zo ook de shardrunner (`../scripts/browsertests.mjs`) en de wachthelpers van de browserscripts (`scripts/wacht.mjs`,
      // test in `lib/browsertests.test.ts`); de rest van `scripts/` (de browserscripts zelf) telt niet.
      include: ["**/*.{ts,tsx}", "../scripts/browserdekking.mjs", "../scripts/browsertoegankelijkheid.mjs", "../scripts/browsertests.mjs",
        "scripts/wacht.mjs", "scripts/svgCommentaar.mjs"],
      exclude: ["**/*.test.ts", "**/*.d.ts", "scripts/test-*.mjs", "test/**", "e2e/**", ".next/**", "node_modules/**", "*.config.*"],
    },
  },
});
