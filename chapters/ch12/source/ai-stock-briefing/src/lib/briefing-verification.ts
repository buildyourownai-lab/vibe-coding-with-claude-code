import "server-only";

import { AsyncLocalStorage } from "node:async_hooks";

export const BRIEFING_VERIFICATION_HEADER = "X-Briefing-Verification-Id";

type Verification = {
  requestId: string;
  fscCalls: number;
  geminiCalls: number;
  dartCalls: number;
  dartRedisCalls: number;
  dartCacheHits: number;
  snapshotHits: number;
  snapshotNoHits: number;
  briefingHits: number;
  briefingNoHits: number;
};

const verification = new AsyncLocalStorage<Verification>();

export function briefingVerificationId(): string | undefined {
  return verification.getStore()?.requestId;
}

export function countBriefingVerification(event: Exclude<keyof Verification, "requestId">): void {
  const current = verification.getStore();
  if (current) current[event] += 1;
}

export function withBriefingVerification<T>(
  requestId: string,
  worker: "web" | "evidence",
  run: () => Promise<T>
): Promise<T> {
  if (!/^[a-f0-9-]{36}$/.test(requestId)) return run();

  const counts: Verification = {
    requestId, fscCalls: 0, geminiCalls: 0, dartCalls: 0, dartRedisCalls: 0, dartCacheHits: 0, snapshotHits: 0, snapshotNoHits: 0,
    briefingHits: 0, briefingNoHits: 0,
  };
  return verification.run(counts, async () => {
    try {
      return await run();
    } finally {
      console.info("briefing_verification", { worker, ...counts });
    }
  });
}
