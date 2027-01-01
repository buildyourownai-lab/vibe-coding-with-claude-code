import { afterEach, expect, it, vi } from "vitest";
import { fetchAptTrades } from "./molit";
import { searchApartments } from "./apartmentSearch";

vi.mock("./region", () => ({ resolveRegion: async () => ({
  status: "resolved", lawdCd: "11680", legalDongName: "대치동", sido: "서울", sigungu: "강남구", displayName: "대치동",
}) }));
const addresses = vi.fn(async () => [{ coords: { lat: 37, lng: 127 } }]);
const places = vi.fn(async () => [{ name: "학교", distanceMeters: 1 }]);
vi.mock("./kakao", async importOriginal => ({
  ...await importOriginal<typeof import("./kakao")>(),
  searchAddress: (...args: []) => addresses(...args),
  searchNearbyByCategory: (...args: []) => places(...args),
  searchNearbyByKeyword: (...args: []) => places(...args),
}));

const criteria = { region: "대치동", minAreaSqm: 80, maxAreaSqm: 90, minPriceManwon: 0,
  maxPriceManwon: 300000, maxSubwayDistanceMeters: 500, maxSchoolDistanceMeters: 500 };
function row(name: string, cancel = false) {
  return `<item><aptNm>${name}</aptNm><umdNm>대치동</umdNm><jibun>3</jibun><dealYear>2027</dealYear><dealMonth>1</dealMonth><dealDay>1</dealDay><excluUseAr>84</excluUseAr><dealAmount>270000</dealAmount><cdealType>${cancel ? "O" : ""}</cdealType></item>`;
}
function xml(items: string[], total = items.length) {
  return new Response(`<response><header><resultCode>00</resultCode></header><body><items>${items.join("")}</items><totalCount>${total}</totalCount></body></response>`);
}
afterEach(() => { vi.useRealTimers(); vi.unstubAllEnvs(); vi.unstubAllGlobals(); });

it("서울 월초에 예산만 변경하면 추가 요청이 없고, 한 시간 뒤 해제 건을 반영한다", async () => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date("2027-01-01T00:10:00+09:00"));
  vi.stubEnv("MOLIT_SERVICE_KEY", "fixture");
  let cancelled = false;
  const network = vi.fn(async (url: string) => {
    if (!url.includes("DEAL_YMD=202701")) return xml([]);
    return xml(cancelled ? [row("가"),row("가",true),row("나",true)] : [row("가"),row("나")]);
  });
  vi.stubGlobal("fetch",network);
  expect((await searchApartments(criteria)).status).toBe("ok");
  expect(addresses).toHaveBeenCalledTimes(1);
  expect(places).toHaveBeenCalledTimes(2);
  expect(network).toHaveBeenCalledTimes(13);
  expect((await searchApartments({...criteria,maxPriceManwon:250000})).status).toBe("no_match");
  expect(network).toHaveBeenCalledTimes(13);
  cancelled = true;
  vi.advanceTimersByTime(3600000);
  expect((await searchApartments(criteria)).status).toBe("no_match");
  expect(network).toHaveBeenCalledTimes(15);
  vi.advanceTimersByTime(23*3600000);
  await searchApartments(criteria);
  expect(network).toHaveBeenCalledTimes(28);
});

it("빈 페이지로 끝난 월은 저장하지 않고 같은 달의 동시 요청은 합친다", async () => {
  vi.stubEnv("MOLIT_SERVICE_KEY", "fixture");
  const network = vi.fn().mockResolvedValueOnce(xml([],1)).mockImplementation(async () => xml([]));
  vi.stubGlobal("fetch",network);
  const get = () => fetchAptTrades({ lawdCd: "11110", dealYmd: "202611" });
  await expect(get()).rejects.toThrow();
  await Promise.all(Array.from({length:10},get));
  expect(network).toHaveBeenCalledTimes(2);
});

it("한 페이지 건수가 0이면 조회 자체를 시작하지 않는다", async () => {
  vi.stubEnv("MOLIT_SERVICE_KEY","fixture");
  const network = vi.fn(async () => xml([]));
  vi.stubGlobal("fetch",network);
  await expect(fetchAptTrades({lawdCd:"11110",dealYmd:"202603",numOfRows:0})).rejects.toThrow();
  expect(network).not.toHaveBeenCalled();
});
