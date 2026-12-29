import test from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, readFileSync, existsSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { execFileSync } from "node:child_process";

// Requires a full clone containing the pinned source tree.
for (const chapter of [14, 16]) {
  test(`chapter ${chapter} builds an isolated V3 comparison tree`, t => {
    const temp = mkdtempSync(join(tmpdir(), "stock comparison "));
    t.after(() => rmSync(temp, { recursive: true, force: true }));
    const target = join(temp, "web");
    const script = fileURLToPath(new URL(`../chapters/ch${chapter}/extract-web.mjs`, import.meta.url));
    const extract = () => execFileSync(process.execPath, [script, target], {stdio:"pipe", cwd:temp});
    extract();
    const has = path => existsSync(join(target, path));
    assert.ok(has("src/app/api/chat/route.ts"));
    assert.equal(has("src/app/api/mobile"), chapter === 16);
    assert.equal(has("src/lib/mobile-api.ts"), chapter === 16);
    for (const folder of ["android", "ios", "docs"]) assert.ok(!has(folder));
    const api = readFileSync(join(target, "src/lib/fsc.ts"), "utf8");
    for (const name of ["getStockPriceInfo", "getStockMarketIndex", "getItemInfo"]) {
      assert.ok(api.includes("Service_V3/" + name + "_V3"));
    }
    assert.throws(extract, /EEXIST/);
    assert.equal(readFileSync(join(target, "src/lib/fsc.ts"), "utf8"), api);
  });
}
