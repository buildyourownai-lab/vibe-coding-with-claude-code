import { expect, it, vi } from "vitest";
import { briefingVerificationId, countBriefingVerification, withBriefingVerification } from "../../src/lib/briefing-verification";

it("pairs Worker logs by request ID and keeps concurrent counters separate", async () => {
  const log = vi.spyOn(console, "info").mockImplementation(() => {});
  const first = "92a667ee-75e2-459d-a52f-1297e6df4e68";
  const second = "def92fea-9a32-403d-a28d-5614ad646f4e";

  try {
    await Promise.all([
      withBriefingVerification(first, "web", async () => {
        await withBriefingVerification(first, "evidence", async () => {
          await Promise.resolve();
          expect(briefingVerificationId()).toBe(first);
          countBriefingVerification("fscCalls");
        });
        countBriefingVerification("geminiCalls");
      }),
      withBriefingVerification(second, "web", async () => {
        await Promise.resolve();
        expect(briefingVerificationId()).toBe(second);
        countBriefingVerification("briefingHits");
      }),
    ]);
    expect(log.mock.calls).toEqual(expect.arrayContaining([
      ["briefing_verification", expect.objectContaining({ requestId: first, worker: "web", fscCalls: 0, geminiCalls: 1 })],
      ["briefing_verification", expect.objectContaining({ requestId: first, worker: "evidence", fscCalls: 1, geminiCalls: 0 })],
      ["briefing_verification", expect.objectContaining({ requestId: second, worker: "web", briefingHits: 1, geminiCalls: 0 })],
    ]));
    expect(briefingVerificationId()).toBeUndefined();
  } finally {
    log.mockRestore();
  }
});
