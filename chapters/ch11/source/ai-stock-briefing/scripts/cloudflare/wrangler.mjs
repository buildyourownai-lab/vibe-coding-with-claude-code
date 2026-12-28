import { spawnSync } from "node:child_process";
// Cloudflare Builds names the web Worker. Its private binding has its own name.
const args = process.argv.slice(2);
const env = { ...process.env };
if (args[0] === "deploy" && args.some((arg, i) =>
  (arg === "-c" || arg === "--config") && args[i + 1] === "wrangler.evidence.jsonc"
)) {
  delete env.WRANGLER_CI_OVERRIDE_NAME;
  delete env.WRANGLER_CI_MATCH_TAG;
}
const result = spawnSync(process.execPath, ["node_modules/wrangler/bin/wrangler.js", ...args], { stdio: "inherit", env });
process.exit(result.status ?? 1);
