import "server-only";

import { AsyncLocalStorage } from "node:async_hooks";

export function briefingEvidenceCredentials() {
  return {
    DATA_GO_KR_SERVICE_KEY: process.env.DATA_GO_KR_SERVICE_KEY,
    OPEN_DART_API_KEY: process.env.OPEN_DART_API_KEY,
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
