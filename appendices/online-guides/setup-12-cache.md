# 12장 · Upstash Redis와 연결값 준비

[12장으로 돌아가기](https://www.studyailab.com/dev/12) · Supabase 연결 뒤에 브리핑 Cache를 준비합니다.

## Redis Cache를 준비합니다

1. [Upstash 공식 Console](https://console.upstash.com/redis)을 엽니다. 처음이면 화면에서 지원하는 방법으로 가입하고, 계정이 있으면 로그인합니다.
2. **Redis**에서 이 실습에 쓸 Database가 있으면 엽니다. 없으면 **Create Database**를 눌러 `ai-stock-briefing-cache`를 만듭니다. 서버에서 가까운 지역을 고르고 **Free ($0)**를 현재 계정에서 선택할 수 있는지 확인합니다. 검증 계정에서는 서울이 목록에 없어 **AWS Tokyo**를 골랐고, **Free ($0)**를 선택했습니다.
3. Database의 REST 접속 정보에서 **REST URL**과 쓰기 가능한 **REST Token**을 확인합니다.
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

등록 뒤에는 Cache가 실제로 값을 읽고 쓰는지 확인합니다. 같은 요청을 다시 보냈을 때 저장한 결과를 사용하는지는 12장의 브리핑 요청으로 확인합니다.
