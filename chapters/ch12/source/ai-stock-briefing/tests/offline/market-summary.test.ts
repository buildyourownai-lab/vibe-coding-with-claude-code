import { afterEach, expect, it, vi } from "vitest";

const source = vi.hoisted(() => ({ stocks: vi.fn(), index: vi.fn() }));
vi.mock("../../src/lib/stock-price-api", () => ({ getLatestStockPrices: source.stocks }));
vi.mock("../../src/lib/market-index-api", () => ({ getLatestIndexQuote: source.index }));

import { getMarketOverview } from "../../src/lib/market";

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

it("stores a Seoul-day summary for five minutes, preserves source dates, and allows uncached measurement", async () => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date("2026-12-08T16:00:00Z"));
  vi.stubEnv("FSC_SNAPSHOT_TRANSPORT", "rest");
  vi.stubEnv("SUPABASE_URL", "https://fixture.supabase.co");
  vi.stubEnv("SUPABASE_SECRET_KEY", "fixture");
  source.stocks.mockResolvedValue({ basDt: "20261208", items: [], totalCount: 0 });
  source.index.mockImplementation((idxNm) => Promise.resolve({
    idxNm, basDt: "20261207", clpr: "1000", vs: "0", fltRt: "0", mkp: "1000",
    hipr: "1000", lopr: "1000", trPrc: "1000000000",
  }));

  const stored = new Map<string, { payload: unknown; expires_at: string }>();
  let ttl = 0;
  const request = vi.fn(async (url: URL, init: RequestInit) => {
    if (init.method === "POST") {
      const row = JSON.parse(String(init.body));
      expect(row.cache_key).toMatch(/^market-summary:v2:202612(09|10)$/);
      stored.set(row.cache_key, row);
      ttl = Date.parse(row.expires_at) - Date.parse(row.created_at);
      return new Response(null, { status: 204 });
    }
    if (init.method === "DELETE") return Response.json([]);
    const key = url.searchParams.get("cache_key")?.slice(3) ?? "";
    const row = stored.get(key);
    return Response.json(row && Date.parse(row.expires_at) > Date.now() ? [row] : []);
  });
  vi.stubGlobal("fetch", request);

  const summary = await getMarketOverview();
  expect(ttl).toBe(300_000);
  expect(stored.has("market-summary:v2:20261209")).toBe(true);
  expect(summary.stockBaseDate).toBe("20261208");
  expect(summary.indices[0].baseDate).toBe("20261207");
  expect(await getMarketOverview()).toEqual(summary);
  expect(source.stocks).toHaveBeenCalledTimes(1);

  const cacheRequests = request.mock.calls.length;
  await getMarketOverview({ bypassSummary: true });
  expect(request).toHaveBeenCalledTimes(cacheRequests);
  expect(source.stocks).toHaveBeenCalledTimes(2);

  vi.setSystemTime(new Date("2026-12-08T16:06:00Z"));
  await getMarketOverview();
  expect(source.stocks).toHaveBeenCalledTimes(3);

  vi.setSystemTime(new Date("2026-12-09T14:59:00Z"));
  await getMarketOverview();
  vi.setSystemTime(new Date("2026-12-09T15:01:00Z"));
  await getMarketOverview();
  expect(stored.has("market-summary:v2:20261210")).toBe(true);
  expect(source.stocks).toHaveBeenCalledTimes(5);
});

it("shares refreshes and shows a dated web fallback only within an hour and the same Seoul day", async () => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date("2030-09-01T01:00:00Z"));
  vi.stubEnv("FSC_SNAPSHOT_TRANSPORT", "rest");
  vi.stubEnv("SUPABASE_URL", "https://fixture.supabase.co");
  vi.stubEnv("SUPABASE_SECRET_KEY", "fixture");
  vi.stubGlobal("fetch", async () => new Response(null, { status: 402 }));
  const store = new Map<string, Response>();
  vi.stubGlobal("caches", { default: {
    match: async (key: string) => store.get(key)?.clone(),
    put: async (key: string, value: Response) => { store.set(key, value); },
  } });
  source.index.mockImplementation(async idxNm => ({ idxNm, basDt: "20300830" }));
  const available = () => source.stocks.mockReset().mockResolvedValue({ basDt: "20300830", items: [], totalCount: 7 });
  available();
  await Promise.all([getMarketOverview(), getMarketOverview()]);
  expect(source.stocks).toHaveBeenCalledTimes(1);
  source.stocks.mockRejectedValue(new Error("unavailable"));
  vi.advanceTimersByTime(301000);
  expect(await getMarketOverview()).toMatchObject({ stockBaseDate: "20300830", refreshFailed: true });
  await expect(getMarketOverview({ bypassSummary: true })).rejects.toThrow("unavailable");
  vi.advanceTimersByTime(3600000);
  await expect(getMarketOverview()).rejects.toThrow("unavailable");
  vi.setSystemTime(new Date("2030-09-01T14:59:50Z"));
  available();
  await getMarketOverview();
  source.stocks.mockRejectedValue(new Error("unavailable"));
  vi.advanceTimersByTime(11000);
  await expect(getMarketOverview()).rejects.toThrow("unavailable");
});
