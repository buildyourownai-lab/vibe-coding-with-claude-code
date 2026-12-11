import "server-only";
import { Redis } from "@upstash/redis";
import {
  getUpstashRedisRestUrl,
  getUpstashRedisRestToken,
  isUpstashRedisConfigured,
  redactUpstashRedisSecrets,
} from "@/lib/server-env";

declare global {
  var __upstashRedis: Redis | undefined;
}

function createClient(): Redis {
  return new Redis({
    url: getUpstashRedisRestUrl(),
    token: getUpstashRedisRestToken(),
  });
}

// next dev의 Fast Refresh로 이 모듈이 다시 로드돼도 클라이언트를 하나만
// 유지한다 (Supabase 쪽 db.ts와 같은 이유).
export function getRedis(): Redis {
  if (!globalThis.__upstashRedis) {
    globalThis.__upstashRedis = createClient();
  }
  return globalThis.__upstashRedis;
}

// The public Worker and the private evidence Worker use the same endpoint, with
// per-request credentials in the evidence Worker. Keep this transport bounded.
export function getDartRedis() {
  const url = new URL(getUpstashRedisRestUrl());
  if (url.protocol !== "https:" || url.username || url.password || url.search || url.hash) {
    throw new Error("OpenDART 공시 캐시 Redis 주소를 확인해 주세요.");
  }
  const token = getUpstashRedisRestToken();

  async function command<T>(...args: Array<string | number>): Promise<T> {
    const response = await fetch(url, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: JSON.stringify(args),
      redirect: "manual",
      cache: "no-store",
      signal: AbortSignal.timeout(2000),
    });
    if (!response.ok) throw new Error("OpenDART 공시 캐시 Redis에 연결하지 못했습니다.");
    const envelope = await response.json() as { result?: T; error?: unknown };
    if (envelope.error || envelope.result === undefined) {
      throw new Error("OpenDART 공시 캐시 Redis에 연결하지 못했습니다.");
    }
    return envelope.result;
  }

  return {
    async mget<T extends unknown[]>(...keys: string[]): Promise<T> {
      const values = await command<Array<string | null>>("MGET", ...keys);
      return values.map((value) => {
        if (typeof value !== "string") return value;
        try { return JSON.parse(value) as unknown; }
        catch { return null; }
      }) as T;
    },
    set(key: string, value: unknown, options: { ex: number; nx?: boolean }) {
      return command<"OK" | null>("SET", key, typeof value === "string" ? value : JSON.stringify(value),
        "EX", options.ex, ...(options.nx ? ["NX"] : []));
    },
    eval(script: string, keys: string[], values: string[]) {
      return command<number>("EVAL", script, keys.length, ...keys, ...values);
    },
  };
}

export function isUpstashConfigured(): boolean {
  return isUpstashRedisConfigured();
}

// URL과 토큰이 예외 메시지에 그대로 실리는 경로를 막는다.
export function toSafeRedisError(err: unknown): Error {
  const message = err instanceof Error ? err.message : String(err);
  return new Error(redactUpstashRedisSecrets(message));
}
