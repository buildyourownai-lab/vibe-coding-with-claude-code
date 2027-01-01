import { readRestCache, writeRestCache, cleanupExpiredRestCache } from "./api-cache-rest";
import "server-only";
import { AsyncLocalStorage } from "node:async_hooks";
import { formatYyyyMmDd } from "./trading-date";

const expiry = new AsyncLocalStorage<{ until: number }>();
function limitExpiry(time: number) {
  const current = expiry.getStore();
  if (current) current.until = Math.min(current.until, Number.isFinite(time) ? time : Date.now());
}
let retryAt = 0;
import type postgres from "postgres";
import { getDb, toSafeDbError } from "@/lib/db";
import { getCacheTransport, isSupabaseDatabaseConfigured } from "@/lib/server-env";
import { countBriefingVerification } from "./briefing-verification";

export const CACHE_TTL_SECONDS = {
  // Compact Worker market summary. The payload keeps the source's trading dates.
  marketSummary: 5 * 60,
  // 최신 거래 기준일을 찾은 결과 — 장중에는 "오늘 데이터가 아직 없다"는
  // 판단이 곧 뒤집힐 수 있어 짧게 둔다.
  latestTradingDate: 60 * 60,
  // 기준일이 확정된 뒤의 주식 시세·최근 1년 차트·시장 지수·상장종목 정보 —
  // 이미 지난 거래일의 값은 더 이상 바뀌지 않는다.
  confirmedMarketData: 24 * 60 * 60,
} as const;

let tableReady: Promise<void> | undefined;

async function createTable(): Promise<void> {
  const sql = getDb();
  await sql`
    create table if not exists api_cache (
      cache_key text primary key,
      payload jsonb not null,
      expires_at timestamptz not null,
      created_at timestamptz not null default now()
    )
  `;
  await sql`
    create index if not exists api_cache_expires_at_idx
      on api_cache (expires_at)
  `;
}

function getTableReady(): Promise<void> {
  if (!tableReady) {
    // 테이블 생성이 실패하면 다음 호출에서 다시 시도할 수 있게 캐시를 비운다.
    tableReady = createTable().catch((err) => {
      tableReady = undefined;
      throw err;
    });
  }
  return tableReady;
}

async function readCache<T>(key: string): Promise<T | undefined> {
  if (getCacheTransport() === "rest") return readRestCache<T>(key, limitExpiry);
  const sql = getDb();
  const rows = await sql<{ payload: T }[]>`
    select payload from api_cache
    where cache_key = ${key} and expires_at > now()
    limit 1
  `;
  return rows[0]?.payload;
}

async function writeCache<T>(
  key: string,
  value: T,
  ttlSeconds: number
): Promise<void> {
  if (getCacheTransport() === "rest") return writeRestCache(key, value, ttlSeconds);
  const sql = getDb();
  await sql`
    insert into api_cache (cache_key, payload, expires_at)
    values (
      ${key},
      ${sql.json(value as unknown as postgres.JSONValue)},
      now() + interval '1 second' * ${ttlSeconds}
    )
    on conflict (cache_key) do update
      set payload = excluded.payload,
          expires_at = excluded.expires_at,
          created_at = now()
  `;
}

// 만료된 캐시만 지운다 — 아직 유효한 캐시나 다른 테이블은 건드리지 않는다.
export async function cleanupExpiredCache(): Promise<number> {
  if (getCacheTransport() === "rest") return cleanupExpiredRestCache();
  const sql = getDb();
  const deleted = await sql`
    delete from api_cache where expires_at <= now() returning cache_key
  `;
  return deleted.length;
}

// 정리를 매번 부르는 대신, 쓸 때마다 낮은 확률로만 함께 청소해 별도의
// 배치 작업 없이도 만료된 행이 계속 쌓이지 않게 한다.
const CLEANUP_PROBABILITY = 0.02;

function logCacheWarning(action: string, err: unknown): void {
  console.warn(
    `Supabase 캐시 ${action} 중 문제가 있어 건너뜁니다:`,
    toSafeDbError(err).message
  );
}

// Supabase 캐시는 있으면 응답을 줄여주는 최적화일 뿐이다. SUPABASE_DATABASE_URL이
// 없거나 Supabase에 일시적으로 접속할 수 없어도 금융위원회 API를 직접 불러
// 항상 정상 동작해야 한다 — 캐시 문제로 화면이 깨지면 안 된다.
export async function withCache<T>(
  key: string,
  ttlSeconds: number,
  compute: () => Promise<T>,
  webFallback?: (previous: T) => T,
): Promise<T> {
  if (getCacheTransport() === "rest") {
    const day = formatYyyyMmDd(new Date());
    const midnight = Date.parse(day.replace(/(....)(..)(..)/, "$1-$2-$3T00:00:00+09:00")) + 86400000;
    const summary = key.startsWith("market-summary:");
    const url = "https://stock.studyailab.com/__reader/market/" + encodeURIComponent(key);
    const edge = summary && typeof caches !== "undefined" ? (caches as CacheStorage & { default?: Cache }).default : undefined;
    const copy = await edge?.match(url).then(r => r?.json() as Promise<{ value: T; until: number }> | undefined).catch(() => undefined);
    if (copy && copy.until > Date.now()) return copy.value;
    const bounds = { until: Math.min(Date.now() + ttlSeconds * 1000, midnight) };
    let value: T;
    try {
      value = await expiry.run(bounds, () => loadCached(key, ttlSeconds, compute));
    } catch (error) {
      const now = Date.now();
      if (summary && webFallback && copy && now < Math.min(midnight, copy.until + 3600000)) {
        return webFallback(copy.value);
      }
      throw error;
    }
    limitExpiry(bounds.until);
    if (edge && bounds.until > Date.now()) {
      await edge.put(url, Response.json({ value, until: bounds.until }, { headers: {
        "Cache-Control": "public, max-age=" + Math.max(1, Math.floor((Math.min(midnight, bounds.until + 3600000) - Date.now()) / 1000)),
      }})).catch(() => console.warn("시장 요약을 지역 저장소에 기록하지 못했습니다."));
    }
    return value;
  }
  return loadCached(key, ttlSeconds, compute);
}

async function loadCached<T>(key: string, ttlSeconds: number, compute: () => Promise<T>): Promise<T> {
  const rest = getCacheTransport() === "rest";
  if (!isSupabaseDatabaseConfigured() || (rest && retryAt > Date.now())) {
    return compute();
  }

  try {
    if (getCacheTransport() === "postgres") await getTableReady();
    const cached = await readCache<T>(key);
    if (cached !== undefined) {
      countBriefingVerification("snapshotHits");
      return cached;
    }
  } catch (err) {
    if (rest) retryAt = Date.now() + 60000;
    logCacheWarning("읽기", err);
  }

  countBriefingVerification("snapshotNoHits");
  const fresh = await compute();
  if (rest) {
    ttlSeconds = Math.min(ttlSeconds, ((expiry.getStore()?.until ?? 0) - Date.now()) / 1000);
    if (ttlSeconds <= 0 || retryAt > Date.now()) return fresh;
  }

  try {
    await writeCache(key, fresh, ttlSeconds);
    if (Math.random() < CLEANUP_PROBABILITY) {
      await cleanupExpiredCache();
    }
  } catch (err) {
    if (rest) retryAt = Date.now() + 60000;
    logCacheWarning("쓰기", err);
  }

  return fresh;
}
