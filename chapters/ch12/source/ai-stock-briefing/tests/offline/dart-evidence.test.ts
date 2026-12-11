import { expect, it, vi } from "vitest";
import worker from "../../cloudflare/briefing-evidence";
import { OpenDartQuotaError } from "@/lib/dart-cache";
import { collectBriefingFacts } from "@/lib/collect-briefing-facts";
import { getUpstashRedisRestToken, getUpstashRedisRestUrl } from "@/lib/server-env";

vi.mock("@/lib/collect-briefing-facts", () => ({ collectBriefingFacts: vi.fn() }));

const request = () => new Request("https://briefing.internal/evidence/000660", {
  method: "POST",
  body: JSON.stringify({
    DATA_GO_KR_SERVICE_KEY: "fixture-fsc",
    OPEN_DART_API_KEY: "fixture-dart",
    UPSTASH_REDIS_REST_URL: "https://fixture-upstash.invalid",
    UPSTASH_REDIS_REST_TOKEN: "fixture-upstash",
  }),
});

it("uses the web Worker's scoped Redis settings and forwards only the quota code and wait", async () => {
  vi.mocked(collectBriefingFacts).mockImplementationOnce(async () => {
    expect(getUpstashRedisRestUrl()).toBe("https://fixture-upstash.invalid");
    expect(getUpstashRedisRestToken()).toBe("fixture-upstash");
    throw new OpenDartQuotaError(Date.now() + 10_000);
  });
  const result = await worker.fetch(request());
  expect(result.status).toBe(429);
  expect(Number(result.headers.get("Retry-After"))).toBeGreaterThan(0);
  expect(await result.json()).toEqual({ code: "DART_QUOTA_EXCEEDED" });
});

it("retains a separate failure status for unavailable evidence", async () => {
  vi.mocked(collectBriefingFacts).mockRejectedValueOnce(new Error("fixture-private-error"));
  const result = await worker.fetch(request());
  expect(result.status).toBe(502);
  expect(await result.text()).toBe("");
});

it("uses bounded Redis REST reads and rejects redirects without sending credentials on", async () => {
  const { getDartRedis } = await import("@/lib/redis");
  vi.stubEnv("UPSTASH_REDIS_REST_URL", "https://fixture-upstash.invalid");
  vi.stubEnv("UPSTASH_REDIS_REST_TOKEN", "fixture-upstash");
  const fetchMock = vi.fn()
    .mockImplementationOnce(() => Promise.resolve(Response.json({ result: ["hit", '{"value":1}'] })))
    .mockImplementationOnce(() => Promise.resolve(new Response(null, {
      status: 302, headers: { Location: "https://unrelated.invalid" },
    })));
  vi.stubGlobal("fetch", fetchMock);

  await expect(getDartRedis().eval("return {}", ["cached", "cooldown"], [])).resolves.toEqual(["hit", '{"value":1}']);
  await expect(getDartRedis().set("cached", { value: 1 }, { ex: 300 })).rejects.toThrow(/Redis/);
  expect(fetchMock).toHaveBeenCalledTimes(2);
  expect(fetchMock.mock.calls[0][1]).toMatchObject({ redirect: "manual", cache: "no-store" });
  expect(fetchMock.mock.calls[0][1].signal).toBeInstanceOf(AbortSignal);
});
