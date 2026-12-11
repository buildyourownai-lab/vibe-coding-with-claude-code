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

[P12-06](https://www.studyailab.com/dev/12#P12-06)으로 브리핑 Cache를 구현한 뒤, 자신의 프로젝트에서도 공시 조회를 재사용하려면 같은 Code 대화에 보냅니다. [P12-08](https://www.studyailab.com/dev/12#P12-08)과 배포 확인을 진행할 때 공시와 브리핑의 재사용 결과를 따로 확인합니다.

~~~prompt
지금 만든 주식서비스에서 OpenDART 공시 호출도 줄여줘.

공시 조회 결과와 유형별 전체 건수를 기존 Upstash Redis에 잠시 저장하고,
같은 회사·기간·유형의 페이지와 조회 건수가 같을 때 목록을 다시 사용해줘.
유형별 전체 건수는 페이지를 옮겨도 재사용하고, 대표 공시 조회에서 이미
받은 유형별 전체 건수는 별도로 다시 요청하지 마. 동시에 들어온 같은
조회는 하나로 합쳐줘.

브리핑 한 번에 필요한 Worker의 외부 요청 수를 세어줘. Cache가 비어 있을
때 저장 결과 확인과 중복 조회 방지를 한 번의 Redis 요청으로 묶고,
결과 저장과 중복 조회 방지 해제도 한 번에 처리해줘. 늦게 끝난 요청이
다른 요청의 잠금을 풀거나 저장 결과를 덮지 않게 해줘.

공시 없음에 해당하는 정상 응답과 요청 제한 코드 020을 구분해줘.
020을 받으면 유효한 저장 결과는 보여주고, 같은 인증키의 새 공시 요청은
잠시 멈춰줘. 내부 대기시간을 OpenDART 한도 해제 시각처럼 표시하지 마.
기존 주가·차트와 공식 공시 유형, 페이지 이동, 원문 링크는 유지해줘.

시험 응답으로 같은 조회를 합치는지, 기간·유형·페이지가 다르면 구분하는지,
020 대기 중에는 새 호출을 보내지 않는지 확인해줘. Cloudflare Worker의
하위 요청 한도를 적용한 검사에서 Cache가 빈 첫 브리핑이 성공하는지도
확인해줘. 운영에서는 Cache가 없는 종목의 첫 브리핑과 같은 조건의 두 번째
브리핑을 비교해줘. 두 Worker의 기록을 요청 ID로 연결하고 금융위원회·
OpenDART·Redis·Gemini 호출 횟수와 결과 재사용 여부를 확인해줘.

실패하면 OpenDART 020, Worker의 요청 한도, 통신 오류를 기록으로 구분해줘.
요청 한도를 소진한 Worker 안에서는 같은 호출을 반복하지 마.
주소·인증키·요청 본문은 로그에 남기지 마.
공시 확인 중 020이 계속되면 실제 조회나 브리핑을 반복하지 말고
공시와 브리핑 재사용을 미확인으로 남겨줘.
~~~
