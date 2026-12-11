import { beforeEach, expect, it, vi } from "vitest";

const redis = vi.hoisted(() => {
  const data = new Map<string, unknown>();
  return {
    data,
    mget: vi.fn(async (...keys: string[]) => keys.map((key) => data.get(key) ?? null)),
    set: vi.fn(async (key: string, value: unknown, options: { nx?: boolean }) => {
      if (options.nx && data.has(key)) return null;
      data.set(key, value);
      return "OK";
    }),
    eval: vi.fn(async (_script: string, [key]: string[], [token]: string[]) =>
      data.get(key) === token ? Number(data.delete(key)) : 0),
  };
});

vi.mock("@/lib/redis", () => ({
  getDartRedis: () => redis,
  isUpstashConfigured: () => process.env.TEST_DART_REDIS === "1",
}));
vi.mock("@/lib/dart-corp-code", () => ({
  findCorpCodeByStockCode: async () => "00164779",
}));

import { cacheDartPage, dartQuotaError, OpenDartQuotaError } from "@/lib/dart-cache";
import { getDisclosurePageByStockCode, getDisclosureTypeCounts } from "@/lib/dart-disclosure-api";

beforeEach(() => {
  redis.data.clear();
  vi.clearAllMocks();
  vi.stubEnv("FSC_SNAPSHOT_TRANSPORT", "postgres");
});

it("collapses concurrent reordered list requests and uses their successful result for five minutes", async () => {
  const first = new URLSearchParams("page_no=1&corp_code=00164779&crtfc_key=fixture-order");
  const second = new URLSearchParams("corp_code=00164779&crtfc_key=fixture-order&page_no=1");
  const load = vi.fn(async () => ({ totalCount: 148 }));
  await expect(Promise.all([
    cacheDartPage("fixture-order", first, load),
    cacheDartPage("fixture-order", second, load),
  ])).resolves.toEqual([{ totalCount: 148 }, { totalCount: 148 }]);
  await expect(cacheDartPage("fixture-order", second, load)).resolves.toEqual({ totalCount: 148 });
  expect(load).toHaveBeenCalledTimes(1);
});

it("defers to the shared Redis lease on Workers and writes the result before releasing", async () => {
  vi.stubEnv("FSC_SNAPSHOT_TRANSPORT", "rest");
  vi.stubEnv("TEST_DART_REDIS", "1");
  const query = new URLSearchParams("corp_code=00164779&page_no=2");
  const load = vi.fn(async () => ({ totalCount: 5 }));
  await expect(Promise.all([
    cacheDartPage("fixture-worker", query, load),
    cacheDartPage("fixture-worker", query, load),
  ])).resolves.toEqual([{ totalCount: 5 }, { totalCount: 5 }]);
  expect(load).toHaveBeenCalledTimes(1);
  expect(redis.set.mock.calls.some(([key, value]) =>
    key.includes("fixture-worker") || JSON.stringify(value)?.includes("fixture-worker")
  )).toBe(false);
  expect(redis.set).toHaveBeenCalledWith(expect.stringMatching(/:lock$/), expect.any(String), { nx: true, ex: 35 });
  expect(redis.set).toHaveBeenCalledWith(expect.stringMatching(/page_no=2$/), expect.any(Object), { ex: 300 });
  expect(redis.eval).toHaveBeenCalled();
});

it("caches provider 013 as zero and suppresses new upstream reads after provider 020", async () => {
  vi.stubEnv("OPEN_DART_API_KEY", "fixture-quota");
  vi.stubEnv("TEST_DART_REDIS", "1");
  const list = vi.fn()
    .mockImplementationOnce(() => Promise.resolve(Response.json({ status: "013" })))
    .mockImplementationOnce(() => Promise.resolve(Response.json({ status: "020" })));
  vi.stubGlobal("fetch", list);

  const getPage = (page: number) => getDisclosurePageByStockCode("000660", "20250101", "20251231", page);
  await expect(getPage(1)).resolves.toMatchObject({ items: [], totalCount: 0 });
  await expect(getPage(2)).rejects.toBeInstanceOf(OpenDartQuotaError);
  await expect(getPage(3)).rejects.toBeInstanceOf(OpenDartQuotaError);
  await expect(getPage(1)).resolves.toMatchObject({ items: [], totalCount: 0 });
  expect(list).toHaveBeenCalledTimes(2);
  expect(redis.set).toHaveBeenCalledWith(expect.stringMatching(/:quota$/), expect.any(Number), { ex: 600 });
});

it("does not poison the shared cache with other failures or cool down a different API key", async () => {
  const query = new URLSearchParams("page_no=4");
  await expect(cacheDartPage("fixture-denied", query, async () => { throw dartQuotaError(); }))
    .rejects.toBeInstanceOf(OpenDartQuotaError);
  await expect(cacheDartPage("fixture-unrelated", query, async () => { throw new Error("HTTP 503"); }))
    .rejects.toThrow("HTTP 503");
  await expect(cacheDartPage("fixture-unrelated", query, async () => "recovered")).resolves.toBe("recovered");
});

it("uses the official totals already returned for A/B/I and skips their duplicate count calls", async () => {
  vi.stubEnv("OPEN_DART_API_KEY", "fixture-known-totals");
  const list = vi.fn(async () => Response.json({ status: "000", total_count: 40 }));
  vi.stubGlobal("fetch", list);
  const counts = await getDisclosureTypeCounts("000660", "20250101", "20251231", { A: 2, B: 0, I: 19 });
  expect(counts.map(({ code, count }) => [code, count])).toEqual([
    ["A", 2], ["B", 0], ["C", 40], ["D", 40], ["E", 40], ["F", 40], ["G", 40],
    ["H", 40], ["I", 19], ["J", 40],
  ]);
  expect(list).toHaveBeenCalledTimes(7);
});
