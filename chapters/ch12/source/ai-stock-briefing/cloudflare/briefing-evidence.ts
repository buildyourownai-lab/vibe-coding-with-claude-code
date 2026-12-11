import { OpenDartQuotaError } from "../src/lib/dart-cache";
import { collectBriefingFacts } from "../src/lib/collect-briefing-facts";

import { withBriefingEvidenceCredentials, type briefingEvidenceCredentials } from "../src/lib/server-env";
import { BRIEFING_VERIFICATION_HEADER, withBriefingVerification } from "../src/lib/briefing-verification";

const worker = {
  async fetch(request: Request): Promise<Response> {
    const match = /^\/evidence\/([0-9A-Z]{6})$/.exec(new URL(request.url).pathname);
    if (request.method !== "POST" || !match) return new Response(null, { status: 400 });

    try {
      const credentials = await request.json() as ReturnType<typeof briefingEvidenceCredentials>;
      if (!credentials?.DATA_GO_KR_SERVICE_KEY || !credentials.OPEN_DART_API_KEY) {
        return new Response(null, { status: 502 });
      }
      const facts = await withBriefingVerification(request.headers.get(BRIEFING_VERIFICATION_HEADER) ?? "", "evidence",
        () => withBriefingEvidenceCredentials(credentials, () => collectBriefingFacts(match[1])));
      return facts ? Response.json(facts) : new Response(null, { status: 404 });
    } catch (error) {
      if (error instanceof OpenDartQuotaError) {
        return Response.json({ code: "DART_QUOTA_EXCEEDED" }, {
          status: 429,
          headers: { "Retry-After": String(Math.max(1, Math.ceil((error.blockedUntil - Date.now()) / 1000))) },
        });
      }
      return new Response(null, { status: 502 });
    }
  },
};

export default worker;
