import "server-only";

import { createHash, randomUUID } from "node:crypto";
import { countBriefingVerification } from "./briefing-verification";
import { getDartRedis, isUpstashConfigured } from "./redis";

const CACHE_SECONDS = 300;
const COOLDOWN_SECONDS = 600;
const LEASE_SECONDS = 35;
const MAX_MEMORY_ENTRIES = 512;
const releaseLease = "if redis.call('GET', KEYS[1]) == ARGV[1] then return redis.call('DEL', KEYS[1]) end return 0";

export const DART_QUOTA_MESSAGE = "OpenDART 요청 한도를 초과했습니다 (코드 020). 잠시 뒤 다시 시도해 주세요.";

export class OpenDartQuotaError extends Error {
  constructor(readonly blockedUntil: number) {
    super(DART_QUOTA_MESSAGE);
    this.name = "OpenDartQuotaError";
  }
}

type Redis = ReturnType<typeof getDartRedis>;
type Entry<T> = { expiresAt: number; value: T };
type Quota = { blockedUntil: number };
const memory = new Map<string, Entry<unknown>>();
const inFlight = new Map<string, Promise<unknown>>();

function remember<T>(key: string, entry: Entry<T>) {
  memory.delete(key);
  memory.set(key, entry);
  if (memory.size > MAX_MEMORY_ENTRIES) {
    const oldest = memory.keys().next().value;
    if (oldest !== undefined) memory.delete(oldest);
  }
}

function fresh<T>(entry: Entry<T> | null | undefined): Entry<T> | undefined {
  return entry && entry.expiresAt > Date.now() ? entry : undefined;
}

function sharedRedis(): Redis | undefined {
  try {
    return isUpstashConfigured() ? getDartRedis() : undefined;
  } catch {
    return undefined;
  }
}

async function redisOr<T>(operation: () => Promise<T>, fallback: T): Promise<T> {
  try { return await operation(); }
  catch { return fallback; }
}

function checkQuota(key: string) {
  const quota = fresh(memory.get(key))?.value as Quota | undefined;
  if (quota) throw new OpenDartQuotaError(quota.blockedUntil);
}

function rememberQuota(key: string, blockedUntil: number) {
  if (Number.isFinite(blockedUntil) && blockedUntil > Date.now()) {
    remember(key, { expiresAt: blockedUntil, value: { blockedUntil } });
  }
}

async function protectQuota<T>(key: string, redis: Redis | undefined, load: () => Promise<T>): Promise<T> {
  checkQuota(key);
  try {
    return await load();
  } catch (error) {
    if (error instanceof OpenDartQuotaError) {
      rememberQuota(key, error.blockedUntil);
      if (redis) await redisOr(() => redis.set(key, error.blockedUntil, { ex: COOLDOWN_SECONDS }), null);
    }
    throw error;
  }
}

export function dartQuotaError() {
  return new OpenDartQuotaError(Date.now() + COOLDOWN_SECONDS * 1000);
}

/** Only a parsed, successful provider response reaches this cache. */
export function cacheDartPage<T>(apiKey: string, query: URLSearchParams, load: () => Promise<T>): Promise<T> {
  const normalized = new URLSearchParams(query);
  normalized.delete("crtfc_key");
  normalized.sort();
  return cachedDartRead(apiKey, "list:" + normalized.toString(), CACHE_SECONDS, load);
}

export function cacheDartCorpCodes<T>(apiKey: string, load: () => Promise<T>): Promise<T> {
  return cachedDartRead(apiKey, "corp-codes", 6 * 60 * 60, load);
}

async function cachedDartRead<T>(
  apiKey: string,
  resource: string,
  cacheSeconds: number,
  load: () => Promise<T>,
): Promise<T> {
  const accountHash = createHash("sha256").update(apiKey).digest("hex");
  const scope = "dart:v1:" + accountHash;
  const quotaKey = `dart:list:v1:${accountHash}:quota`;
  const key = scope + ":" + resource;

  const cached = fresh(memory.get(key)) as Entry<T> | undefined;
  if (cached) {
    countBriefingVerification("dartCacheHits");
    return cached.value;
  }

  // Cloudflare can run requests with different I/O contexts in the same isolate.
  // There, share the Redis result/lease, not an in-flight fetch tied to another request.
  if (process.env.FSC_SNAPSHOT_TRANSPORT === "rest") return loadDartResource(key, quotaKey, cacheSeconds, load);
  const pending = inFlight.get(key) as Promise<T> | undefined;
  if (pending) return pending;
  const started = loadDartResource(key, quotaKey, cacheSeconds, load).finally(() => { inFlight.delete(key); });
  inFlight.set(key, started);
  return started;
}

async function readShared<T>(redis: Redis, key: string, quotaKey: string) {
  const [entry, blockedUntil] = await redisOr(
    () => redis.mget<[Entry<T> | null, number | null]>(key, quotaKey), [null, null],
  );
  const valid = fresh(entry);
  if (valid) {
    remember(key, valid);
    countBriefingVerification("dartCacheHits");
  }
  if (blockedUntil !== null) rememberQuota(quotaKey, blockedUntil);
  return valid;
}

async function loadDartResource<T>(
  key: string,
  quotaKey: string,
  cacheSeconds: number,
  load: () => Promise<T>,
): Promise<T> {
  const redis = sharedRedis();
  if (redis) {
    const entry = await readShared<T>(redis, key, quotaKey);
    if (entry) return entry.value;
  }
  checkQuota(quotaKey);

  const lockKey = key + ":lock";
  const token = randomUUID();
  let leased = false;
  if (redis) {
    const deadline = Date.now() + LEASE_SECONDS * 1000;
    let delay = 200;
    for (;;) {
      const state = await redisOr(() => redis.set(lockKey, token, { nx: true, ex: LEASE_SECONDS }), undefined);
      if (state === undefined) break;
      if (state === "OK") {
        leased = true;
        break;
      }
      if (Date.now() >= deadline) throw new Error("같은 OpenDART 공시 조회가 진행 중입니다. 잠시 뒤 다시 시도해 주세요.");
      await new Promise((resolve) => setTimeout(resolve, delay));
      delay = Math.min(delay * 2, 1500);
      const entry = await readShared<T>(redis, key, quotaKey);
      if (entry) return entry.value;
      checkQuota(quotaKey);
    }
  }

  try {
    // A previous lease may have saved a result just before this lease was acquired.
    if (redis && leased) {
      const entry = await readShared<T>(redis, key, quotaKey);
      if (entry) return entry.value;
    }
    const value = await protectQuota(quotaKey, redis, load);
    const entry = { expiresAt: Date.now() + cacheSeconds * 1000, value };
    remember(key, entry);
    if (redis) await redisOr(() => redis.set(key, entry, { ex: cacheSeconds }), null);
    return value;
  } finally {
    if (redis && leased) await redisOr(() => redis.eval(releaseLease, [lockKey], [token]), null);
  }
}
