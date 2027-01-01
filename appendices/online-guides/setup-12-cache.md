# 12장 · Upstash Redis와 연결값 준비

[12장으로 돌아가기](https://www.studyailab.com/dev/12) · Supabase 연결 뒤에 브리핑 Cache를 준비합니다.

## Redis Cache를 준비합니다

1. [Upstash 공식 Console](https://console.upstash.com/redis)을 엽니다. 처음이면 화면에서 지원하는 방법으로 가입하고, 계정이 있으면 로그인합니다.
2. **Redis**에서 이 실습에 쓸 Database가 있으면 엽니다. 없으면 **Create Database**를 눌러 `ai-stock-briefing-cache`를 만듭니다. 서버에서 가까운 지역을 고르고 **Free ($0)**를 현재 계정에서 선택할 수 있는지 확인합니다. 검증 계정에서는 서울이 목록에 없어 **AWS Tokyo**를 골랐고, **Free ($0)**를 선택했습니다.
3. Database의 **REST** 탭에서 **REST URL**과 기본 **REST Token**을 복사합니다. 브리핑을 저장하려면 쓰기 권한이 필요하므로 **Read-Only Token**은 끈 상태로 둡니다. [Upstash REST API 안내](https://upstash.com/docs/redis/features/restapi)
4. [P12-02](https://www.studyailab.com/dev/12#P12-02)의 로컬 입력창에서 **Upstash Redis REST URL**과 **Upstash Redis REST Token**에 직접 입력해 저장합니다. 이미 저장한 Supabase 연결값과 올바른 Redis 연결값은 그대로 둡니다.
5. 배포할 때는 웹 Worker의 **Variables and Secrets**에 `UPSTASH_REDIS_REST_URL`과 `UPSTASH_REDIS_REST_TOKEN`을 직접 넣습니다. 실제 값은 대화창·코드·Git에 붙여 넣지 않습니다.

~~~prompt
같은 근거로 만든 Gemini 브리핑을 Upstash Redis에 Cache해줘.

접속 정보는 내가 안전한 입력 위치에 직접 넣을게. 실제 값은 대화창이나
코드에 붙여 넣지 말고 `UPSTASH_REDIS_REST_URL`과
`UPSTASH_REDIS_REST_TOKEN` 환경변수로만 읽어줘.

URL과 Token은 서버에서만 사용하고 브라우저·로그·오류·검증 결과에
내보내지 마. 별도 Secret 스캔은 실행하지 마.
~~~

## 준비 후 다음 단계

운영 주소에서 시장 지수와 등락률 순위, 종목 상세의 차트와 공시가 실제로 표시되는지 확인합니다. [P12-10](https://www.studyailab.com/dev/12#P12-10)으로 같은 종목의 브리핑을 두 번 확인하고, 같은 근거와 Cache 유효시간 안에서 저장한 결과를 재사용했는지 서버의 처리 기록을 봅니다.

## OpenDART 요청 제한이 나오면

`020`은 OpenDART가 요청을 제한했다는 뜻입니다. 이미 확인한 시세와 차트 결과는 남겨 두고, 공시 확인과 브리핑 재사용은 OpenDART 응답이 돌아올 때 이어서 확인합니다. 공시 페이지를 계속 새로고침하거나 브리핑 버튼을 반복해서 누르면 요청이 더 늘어날 수 있습니다.

[오픈API 이용현황](https://opendart.fss.or.kr/mng/apiUsageStatusView.do)에서 사용량을 확인합니다. 같은 키를 사용하는 개발 서버, 다른 배포 환경, 자동 테스트나 예약 작업이 있다면 함께 확인합니다. 코드 `020`만으로는 제한 범위와 풀리는 시각을 알 수 없습니다. [OpenDART 공시검색 개발가이드](https://opendart.fss.or.kr/guide/detail.do?apiGrpCd=DS001&apiId=2019001)

12장 공개 완성 소스는 같은 조건의 공시 조회 결과와 유형별 건수를 Upstash Redis에 잠시 보관합니다. 동일한 요청이 겹치면 호출을 합치고, `020` 응답 뒤에는 새 호출을 잠시 멈춥니다. 유효한 저장 결과가 있으면 자료를 표시합니다. 이 동작을 결과 비교나 복구에 사용하려면 [12장 자료 안내](https://www.studyailab.com/dev/12#sources)에서 완성 소스를 확인합니다.

## 공시는 보이는데 브리핑이 실패하면

화면의 ‘연결 실패’만으로 원인을 정하기 어렵습니다. 같은 요청 ID의 내부 Worker 기록을 보고 OpenDART가 응답으로 보낸 `020`인지, Cloudflare Worker에서 외부 요청 횟수 한도를 넘었는지, 통신이 시간 초과됐는지 확인합니다. Worker 한도에는 OpenDART와 Redis, 시세·저장소 요청도 각각 포함됩니다. Cloudflare 무료 Workers의 외부 요청 한도는 실행 한 번에 50회입니다. [Cloudflare Workers 한도](https://developers.cloudflare.com/workers/platform/limits/#subrequests)

운영 실습에서는 Cache가 비어 있을 때 공시 조회 11회와 Redis 요청 55회가 필요해 한도를 넘었습니다. 저장된 공시 확인과 중복 조회 방지를 한 번에 처리하고, 결과 저장과 중복 조회 방지 해제도 한 번에 처리해 Redis 요청을 22회로 줄였습니다. 카카오에서 실패를 재현한 뒤 수정한 배포에서 다시 성공했습니다. LG전자 첫 브리핑은 공시 목록을 원본에서 받았고, 두 번째는 금융위원회·OpenDART·Gemini를 다시 호출하지 않았습니다. [운영 실습](https://ai-stock-briefing-ai13.buildyourownai.workers.dev/)

## OpenDART 공시 호출 줄이기 보완 요청문

현재 코스에서는 [P12-06](https://www.studyailab.com/dev/12#P12-06)에서 브리핑과 공시 Cache를 함께 적용하고, [P12-08](https://www.studyailab.com/dev/12#P12-08)에서 첫 조회와 재조회를 확인합니다. 이전 요청문으로 진행했다면 현재 P12-06을 같은 Code 대화에 보내 공시 Cache가 이미 적용됐는지 확인하세요.

## 시세까지 멈췄다면

시장 첫 화면과 종목 차트가 함께 멈추면 오류가 난 시각과 화면 문구를 Claude에게 알려 주세요. 같은 시각의 기록에서 저장한 자료를 읽다가 멈췄는지, 금융위원회에서 새 자료를 받지 못했는지 확인해 달라고 하세요. Supabase에서 HTTP 402가 나오면 프로젝트의 사용량과 결제 상태를 확인합니다. 이 번호만 보고 어떤 한도를 넘었는지 판단하기는 어렵습니다.

시장 화면에 갱신 실패 안내가 보이면 시세 기준일을 먼저 읽으세요. 이전 요약은 같은 날, 만료 후 최대 한 시간까지만 웹에 보일 수 있습니다. 저장본이 없으면 조회 불가 안내가 나옵니다. 오래된 수치로 새 브리핑을 만들지 않습니다.

## 이미 실습을 마쳤다면

만든 프로젝트를 먼저 보관하세요. Claude Desktop의 Code 탭에서 해당 프로젝트를 열고 아래 문장 중 필요한 것만 보내세요. 배포 전에는 바뀐 내용과 시험 결과를 확인하세요.

**아파트 찾기**

> 지금 만든 검색 기능을 유지하면서 [7장의 검색 규칙](https://www.studyailab.com/dev/07#P07-02)과 [8장의 배포 준비](https://www.studyailab.com/dev/08#P08-05)에서 월별 자료를 다시 쓰는 부분만 확인해줘. 빠진 부분을 적용하고 모의 자료로 예산을 바꿨을 때와 해제 건이 추가됐을 때의 결과를 비교해줘. 아직 배포하지 마.

**주식서비스**

> [12장 저장 기준](https://www.studyailab.com/dev/12#P12-04)과 [공시 재사용](https://www.studyailab.com/dev/12#P12-06)을 지금 만든 프로젝트와 비교해줘. 빠진 부분만 적용하고 [저장과 호출 검사](https://www.studyailab.com/dev/12#P12-08)를 모의 응답으로 진행해줘. 갱신 실패 때 어떤 문구와 날짜가 보이는지 알려줘. 아직 배포하지 마.
