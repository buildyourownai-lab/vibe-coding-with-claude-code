"use server";

import { briefingEvidenceCredentials } from "@/lib/server-env";
import { collectBriefingFacts } from "@/lib/collect-briefing-facts";
import { DART_QUOTA_MESSAGE, OpenDartQuotaError } from "@/lib/dart-cache";
import { getCloudflareContext } from "@opennextjs/cloudflare";
import type { BriefingFacts } from "@/lib/briefing-facts";
import { buildEvidencePacket, briefingText, generateStockBriefing, GeminiRateLimitError, isRetryableGeminiError, verifyStockBriefing, type EvidencePacket, type StructuredBriefing } from "@/lib/gemini-briefing-api";
import { GEMINI_MODEL_ID } from "@/lib/gemini-config";
import { findUnknownNumbers } from "@/lib/briefing-verify";
import { getCachedBriefing, setCachedBriefing } from "@/lib/briefing-cache";
import { getGeminiRateLimitState, recordGeminiRateLimit } from "@/lib/gemini-rate-limit";
import { briefingVerificationId, BRIEFING_VERIFICATION_HEADER, countBriefingVerification, withBriefingVerification } from "@/lib/briefing-verification";

export interface RateLimitInfo {
  blockedUntil: string;
  retryAtKnown: boolean;
}

export type BriefingActionResult =
  | { facts: BriefingFacts; packet: EvidencePacket; briefing: StructuredBriefing; model: string; generatedAt: string }
  | { facts: BriefingFacts; packet: EvidencePacket; aiError: string; retryable: boolean }
  | { facts: BriefingFacts; packet: EvidencePacket; rateLimited: RateLimitInfo; retryable: true }
  | { error: string; retryable: boolean; dartBlockedUntil?: number };

// 클라이언트는 종목코드만 넘긴다. 시세·지수·차트·공시는 여기서 금융위원회·
// OpenDART API로 다시 조회해 쓴다 — 클라이언트가 보낸 값을 그대로 믿고
// Gemini에 넘기지 않는다.
export async function generateStockBriefingAction(
  code: string
): Promise<BriefingActionResult> {
  if (process.env.CLOUDFLARE_BRIEFING_EVIDENCE === "1") {
    return withBriefingVerification(crypto.randomUUID(), "web", () => generateBriefing(code));
  }
  return generateBriefing(code);
}

async function generateBriefing(code: string): Promise<BriefingActionResult> {
  let facts: BriefingFacts | null;
  if (process.env.CLOUDFLARE_BRIEFING_EVIDENCE === "1") {
    const stockCode = code.trim().toUpperCase();
    if (!/^[0-9A-Z]{6}$/.test(stockCode)) {
      return { error: "종목코드를 확인해 주세요.", retryable: false };
    }
    try {
      const { env } = await getCloudflareContext({ async: true });
      const binding = (env as unknown as {
        BRIEFING_EVIDENCE: { fetch(request: Request): Promise<Response> };
      }).BRIEFING_EVIDENCE;
      if (!binding) throw new Error("Briefing evidence binding is missing");
      const headers = new Headers({ "Content-Type": "application/json" });
      const verificationId = briefingVerificationId();
      if (verificationId) headers.set(BRIEFING_VERIFICATION_HEADER, verificationId);
      const response = await binding.fetch(new Request(
        `https://briefing.internal/evidence/${stockCode}`,
        { method: "POST", headers, body: JSON.stringify(briefingEvidenceCredentials()) },
      ));
      if (response.status === 400) return { error: "종목코드를 확인해 주세요.", retryable: false };
      if (response.status === 429) {
        const seconds = Number(response.headers.get("Retry-After"));
        const delay = Number.isFinite(seconds) && seconds > 0 ? Math.min(seconds, 600) : 600;
        return { error: DART_QUOTA_MESSAGE, retryable: true, dartBlockedUntil: Date.now() + delay * 1000 };
      }
      if (response.status === 404) facts = null;
      else if (!response.ok) throw new Error("Briefing evidence unavailable");
      else facts = await (await response.json()) as BriefingFacts;
    } catch {
      return { error: "브리핑 근거를 가져오지 못했습니다. 잠시 뒤 다시 시도해 주세요.", retryable: true };
    }
  } else {
    try {
      facts = await collectBriefingFacts(code);
    } catch (error) {
      if (error instanceof OpenDartQuotaError) {
        return { error: error.message, retryable: true, dartBlockedUntil: error.blockedUntil };
      }
      throw error;
    }
  }
  if (!facts) {
    return { error: "종목 시세를 찾지 못해 브리핑을 만들 수 없습니다.", retryable: false };
  }
  const packet = buildEvidencePacket(facts);

  const cached = await getCachedBriefing(code, packet);
  if (cached !== undefined) {
    countBriefingVerification("briefingHits");
    return { facts, packet, briefing: cached, model: GEMINI_MODEL_ID, generatedAt: packet.generatedAt };
  }
  countBriefingVerification("briefingNoHits");

  const activeRateLimit = await getGeminiRateLimitState();
  if (activeRateLimit) {
    return { facts, packet, rateLimited: { blockedUntil: activeRateLimit.blockedUntil, retryAtKnown: activeRateLimit.retryTimeKnown }, retryable: true };
  }

  // Gemini가 만든 문단은 화면에 바로 보여주지 않는다. 먼저 (1) 우리가 주지
  // 않은 숫자가 섞였는지 프로그램이 직접 확인하고, (2) 통과하면 같은 사실을
  // 다시 주고 투자 추천·목표주가·미래 예측·근거 없는 인과관계가 있는지
  // Gemini에게 한 번 더 검증시킨다. 둘 중 하나라도 걸리면 표시하지 않는다.
  try {
    const briefing = await generateStockBriefing(packet);
    const candidateText = briefingText(briefing);

    const unknownNumbers = findUnknownNumbers(candidateText, facts);
    if (unknownNumbers.length > 0) {
      return {
        facts, packet,
        aiError: `AI가 만든 설명에 우리가 주지 않은 숫자(${unknownNumbers.join(", ")})가 있어 표시하지 않았습니다.`,
        retryable: true,
      };
    }

    const verdict = await verifyStockBriefing(facts, candidateText);
    const violations: string[] = [];
    if (verdict.hasUnprovidedFacts) violations.push("제공되지 않은 사실 포함");
    if (verdict.hasInvestmentRecommendation) violations.push("투자 추천");
    if (verdict.hasTargetPrice) violations.push("목표주가 제시");
    if (verdict.hasFuturePrediction) violations.push("미래 가격·실적 예측");
    if (verdict.hasUnverifiedCausalClaim) violations.push("근거 없는 인과관계 단정");

    if (violations.length > 0) {
      return {
        facts, packet,
        aiError: `AI가 만든 설명이 조건을 지키지 않아 표시하지 않았습니다: ${violations.join(", ")}.`,
        retryable: true,
      };
    }

    await setCachedBriefing(code, packet, briefing);
    return { facts, packet, briefing, model: GEMINI_MODEL_ID, generatedAt: packet.generatedAt };
  } catch (err) {
    if (err instanceof GeminiRateLimitError) {
      const state = await recordGeminiRateLimit(err.retryAfterSeconds);
      return { facts, packet, rateLimited: { blockedUntil: state.blockedUntil, retryAtKnown: state.retryTimeKnown }, retryable: true };
    }
    return {
      facts, packet,
      aiError: err instanceof Error ? err.message : String(err),
      retryable: isRetryableGeminiError(err),
    };
  }
}
