import { execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const revision = "99164b2a1367638ed9c7db2399b2e1c404d25f9b";
const source = revision + ":chapters/ch22/source/ai-stock-briefing";
const repo = fileURLToPath(new URL("../../../", import.meta.url));
const files = [
  ".gitignore", "eslint.config.mjs", "next-env.d.ts", "next.config.ts",
  "package-lock.json", "package.json", "tsconfig.json", "src", "tests/unit",
];

function git(...args) {
  return execFileSync("git", args, { cwd: repo, maxBuffer: 8 * 1024 * 1024 });
}

export function extractWeb(includeMobileApi) {
  if (process.argv.length !== 3 || !process.argv[2].trim()) {
    throw new Error("아직 없는 새 폴더의 경로를 한 개 지정하세요.");
  }
  const output = resolve(process.argv[2]);
  const entries = git("ls-tree", "-rz", source, "--", ...files)
    .toString().split("\0").filter(Boolean);
  const selected = new Map();
  for (const entry of entries) {
    const [metadata, path] = entry.split("\t");
    const [mode, type, id] = metadata.split(" ");
    if (!/^100(644|755)$/.test(mode) || type !== "blob" ||
        !path || path.includes("\\") || path.split("/").some(p => !p || p === "." || p === "..")) {
      throw new Error("예상하지 않은 Git 항목입니다.");
    }
    if (!includeMobileApi && (path.startsWith("src/app/api/mobile/") || path === "src/lib/mobile-api.ts")) continue;
    selected.set(path, git("cat-file", "blob", id));
  }
  // 고정판의 구형 금융위원회 주소만 12장과 같은 V3로 맞춘다.
  const api = "src/lib/fsc.ts";
  let sourceText = selected.get(api).toString();
  for (const [oldPath, newPath] of [
    ["https://apis.data.go.kr/1160100/service", "https://apis.data.go.kr/1160100"],
    ["GetStockSecuritiesInfoService/getStockPriceInfo", "GetStockSecuritiesInfoService_V3/getStockPriceInfo_V3"],
    ["GetMarketIndexInfoService/getStockMarketIndex", "GetMarketIndexInfoService_V3/getStockMarketIndex_V3"],
    ["GetKrxListedInfoService/getItemInfo", "GetKrxListedInfoService_V3/getItemInfo_V3"],
  ]) {
    if (sourceText.split(oldPath).length !== 2) throw new Error("고정판 API 주소가 예상과 다릅니다.");
    sourceText = sourceText.replace(oldPath, newPath);
  }
  selected.set(api, sourceText);

  // 복사하지 않는 구판의 도구와 통합 검사를 npm 메뉴에서 제외한다.
  const pkg = JSON.parse(selected.get("package.json").toString());
  pkg.scripts = Object.fromEntries(["test", "lint", "build", "dev", "start"].map(k => [k, pkg.scripts[k]]));
  selected.set("package.json", JSON.stringify(pkg, null, 2) + "\n");

  mkdirSync(output); // 기존 폴더라면 비어 있어도 중단한다.
  for (const [path, data] of selected) {
    const destination = join(output, path);
    mkdirSync(dirname(destination), { recursive: true });
    writeFileSync(destination, data, { flag: "wx" });
  }
  console.log("비교용 웹 소스", revision, output, selected.size + "개 파일");
  console.log(includeMobileApi ? "앱 API 포함" : "앱 API 제외");
}

if (resolve(process.argv[1]) === fileURLToPath(import.meta.url)) extractWeb(false);
