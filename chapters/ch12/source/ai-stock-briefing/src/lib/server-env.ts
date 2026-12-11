import "server-only";
import { redactSecret } from "@/lib/redact";

import { AsyncLocalStorage } from "node:async_hooks";

export function briefingEvidenceCredentials() {
  return {
    DATA_GO_KR_SERVICE_KEY: process.env.DATA_GO_KR_SERVICE_KEY,
    OPEN_DART_API_KEY: process.env.OPEN_DART_API_KEY,
    SUPABASE_URL: process.env.SUPABASE_URL,
    SUPABASE_SECRET_KEY: process.env.SUPABASE_SECRET_KEY,
    UPSTASH_REDIS_REST_URL: process.env.UPSTASH_REDIS_REST_URL,
    UPSTASH_REDIS_REST_TOKEN: process.env.UPSTASH_REDIS_REST_TOKEN,
  };
}

type EvidenceCredentials = ReturnType<typeof briefingEvidenceCredentials>;
const evidenceCredentials = new AsyncLocalStorage<EvidenceCredentials>();

export function withBriefingEvidenceCredentials<T>(credentials: EvidenceCredentials, collect: () => T): T {
  return evidenceCredentials.run(credentials, collect);
}

function evidenceCredential(name: keyof EvidenceCredentials): string | undefined {
  const scoped = evidenceCredentials.getStore();
  return scoped ? scoped[name] : process.env[name];
}

export function getDataGoKrServiceKey(): string {
  const key = evidenceCredential("DATA_GO_KR_SERVICE_KEY");
  if (!key) {
    throw new Error(
      "DATA_GO_KR_SERVICE_KEY가 설정되지 않았습니다. .env.local을 확인하세요."
    );
  }
  return key;
}

export function getOpenDartApiKey(): string {
  const key = evidenceCredential("OPEN_DART_API_KEY");
  if (!key) {
    throw new Error(
      "OPEN_DART_API_KEY가 설정되지 않았습니다. .env.local을 확인하세요."
    );
  }
  return key;
}

export function getGeminiApiKey(): string {
  const key = process.env.GEMINI_API_KEY;
  if (!key) {
    throw new Error(
      "GEMINI_API_KEY가 설정되지 않았습니다. .env.local을 확인하세요."
    );
  }
  return key;
}

// 로컬과 배포 환경에서 같은 환경변수 이름을 사용한다.
function getSupabaseDatabaseUrlIfSet(): string | undefined {
  return process.env.SUPABASE_DATABASE_URL;
}

function getUpstashRedisRestUrlIfSet(): string | undefined {
  return evidenceCredential("UPSTASH_REDIS_REST_URL");
}

function getUpstashRedisRestTokenIfSet(): string | undefined {
  return evidenceCredential("UPSTASH_REDIS_REST_TOKEN");
}

export function getSupabaseDatabaseUrl(): string {
  const url = getSupabaseDatabaseUrlIfSet();
  if (!url) {
    throw new Error(
      "SUPABASE_DATABASE_URL이 설정되지 않았습니다. .env.local을 확인하세요."
    );
  }
  return url;
}

export function isSupabaseDatabaseConfigured(): boolean {
  return getCacheTransport() === "rest"
    ? Boolean(evidenceCredential("SUPABASE_URL") && evidenceCredential("SUPABASE_SECRET_KEY"))
    : Boolean(getSupabaseDatabaseUrlIfSet());
}

export function redactSupabaseDatabaseUrl(message: string): string {
  return redactSecret(message, getSupabaseDatabaseUrlIfSet());
}

export function getUpstashRedisRestUrl(): string {
  const url = getUpstashRedisRestUrlIfSet();
  if (!url) {
    throw new Error(
      "UPSTASH_REDIS_REST_URL이 설정되지 않았습니다. .env.local을 확인하세요."
    );
  }
  return url;
}

export function getUpstashRedisRestToken(): string {
  const token = getUpstashRedisRestTokenIfSet();
  if (!token) {
    throw new Error(
      "UPSTASH_REDIS_REST_TOKEN이 설정되지 않았습니다. .env.local을 확인하세요."
    );
  }
  return token;
}

export function isUpstashRedisConfigured(): boolean {
  return Boolean(
    getUpstashRedisRestUrlIfSet() && getUpstashRedisRestTokenIfSet()
  );
}

export function redactUpstashRedisSecrets(message: string): string {
  const withoutToken = redactSecret(message, getUpstashRedisRestTokenIfSet());
  return redactSecret(withoutToken, getUpstashRedisRestUrlIfSet());
}

export function getCacheTransport(): "rest" | "postgres" {
  const value = process.env.FSC_SNAPSHOT_TRANSPORT;
  if (!value || value === "postgres") return "postgres";
  if (value === "rest") return "rest";
  throw new Error("FSC_SNAPSHOT_TRANSPORT must be rest or postgres");
}
export function getSupabaseRestConfig(): { url: URL; key: string } {
  const key = evidenceCredential("SUPABASE_SECRET_KEY");
  let url: URL;
  try { url = new URL(evidenceCredential("SUPABASE_URL") ?? ""); }
  catch { throw new Error("Invalid SUPABASE_URL"); }
  if (url.protocol !== "https:" || url.username || url.password || url.search || url.hash || url.pathname !== "/" || !key) {
    throw new Error("Invalid Supabase REST configuration");
  }
  return { url, key };
}
