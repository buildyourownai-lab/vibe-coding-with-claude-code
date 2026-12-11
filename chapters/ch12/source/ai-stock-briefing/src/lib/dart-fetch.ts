import "server-only";
import { briefingVerificationId, countBriefingVerification } from "./briefing-verification";
// Never include request URLs (which contain credentials) or provider bodies in errors.
export async function fetchDart(url: string | URL): Promise<Response> {
  let response: Response;
  try {
    countBriefingVerification("dartCalls");
    response = await fetch(url, {
      ...(process.env.FSC_SNAPSHOT_TRANSPORT === "rest" ? { cache: "no-store" as const } : {}),
      headers: { Accept: "application/json, application/zip", "User-Agent": "BookStockBriefing/1.0" },
      redirect: "manual", signal: AbortSignal.timeout(30_000),
    });
  } catch (error) {
    let category = "connection";
    if (error instanceof Error) {
      if (/\bsubrequests?\b/i.test(error.message)) category = "subrequest-limit";
      else if (error.name === "TimeoutError") category = "timeout";
      else if (/\b(?:tls|ssl|handshake|certificate)\b/i.test(error.message)) category = "tls";
    }
    console.info("opendart_transport_failure", { requestId: briefingVerificationId(), phase: "fetch", category });
    throw new Error("OpenDART 요청에 실패했습니다.");
  }
  if (!response.ok) throw new Error(`OpenDART HTTP ${response.status}`);
  return response;
}
