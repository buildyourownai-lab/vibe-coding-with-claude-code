import "server-only";

import { getStockHistorySnapshot } from "./stock-price-api";
import { getLatestIndexQuote } from "./market-index-api";
import { DISCLOSURE_TYPES, getDisclosurePageByStockCode, getDisclosureTypeCounts, getRecentDisclosuresByStockCode, type DisclosureTypeCode } from "./dart-disclosure-api";
import { formatYyyyMmDd, subtractDaysYyyyMmDd } from "./trading-date";
import { formatBaseDateLabel } from "./format";
import {
  buildMarketComparison,
  buildPriceFlow,
  buildUnknownCaveats,
  type BriefingFacts,
} from "./briefing-facts";

export async function collectBriefingFacts(code: string): Promise<BriefingFacts | null> {
  const snapshot = await getStockHistorySnapshot(code);
  if (!snapshot) {
    return null;
  }

  const endDate = formatYyyyMmDd(new Date());
  const beginDate = subtractDaysYyyyMmDd(endDate, 365);

  const representativeTypes: DisclosureTypeCode[] = ["A", "B", "I"];
  const [kospi, kosdaq, disclosurePage, typeCounts, ...typedPages] = await Promise.all([
    getLatestIndexQuote("코스피"),
    getLatestIndexQuote("코스닥"),
    getRecentDisclosuresByStockCode(code, beginDate, endDate),
    getDisclosureTypeCounts(code, beginDate, endDate),
    ...representativeTypes.map((disclosureType) => getDisclosurePageByStockCode(code, beginDate, endDate, 1, { disclosureType })),
  ]);

  const { item, basDt, yearly } = snapshot;
  const stockFact = {
    name: item.itmsNm,
    code: item.srtnCd,
    market: item.mrktCtg,
    baseDate: basDt,
    price: Number(item.clpr),
    change: Number(item.vs),
    changeRate: Number(item.fltRt),
  };

  const disclosureFacts = {
    source: "금융감독원 OpenDART",
    beginDate: disclosurePage.beginDate,
    endDate: disclosurePage.endDate,
    totalCount: disclosurePage.totalCount,
    items: disclosurePage.items,
    typeCounts,
    representative: typedPages.flatMap((page, index) => page.items.map((item) => ({
      ...item,
      disclosureType: representativeTypes[index],
      disclosureTypeLabel: DISCLOSURE_TYPES.find((type) => type.code === representativeTypes[index])!.label,
      selectionReason: "OpenDART 공식 공시유형과 접수일 기준",
    }))).sort((a, b) => b.receiptDate.localeCompare(a.receiptDate)).slice(0, 3),
  };
  const facts: BriefingFacts = {
    generatedAt: formatBaseDateLabel(endDate),
    stock: stockFact,
    marketComparison: buildMarketComparison(
      stockFact,
      [kospi, kosdaq].map((idx) => ({
        name: idx.idxNm,
        baseDate: idx.basDt,
        value: Number(idx.clpr),
        change: Number(idx.vs),
        changeRate: Number(idx.fltRt),
      }))
    ),
    priceFlow: buildPriceFlow(stockFact, yearly.bars),
    disclosures: disclosureFacts,
    unknownCaveats: buildUnknownCaveats(disclosureFacts),
  };
  return facts;
}
