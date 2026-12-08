# 12장 · Supabase 프로젝트와 연결값 준비

## Supabase 프로젝트를 준비합니다

1. [12장의 로컬 입력창 요청](https://www.studyailab.com/dev/12#P12-02)을 실행합니다. 이미 입력창을 열었다면 같은 창을 씁니다.
2. [Supabase Dashboard](https://supabase.com/dashboard)에 로그인합니다. 사용할 프로젝트를 열거나, 현재 계정의 플랜·용량·비용을 확인해 `ai-stock-briefing-db`를 만듭니다. 검증에 사용한 프로젝트는 **Seoul, South Korea**에 있습니다.
3. 생성한 프로젝트가 연결 가능한 상태인지 확인합니다.

## 로컬 Node와 Workers를 연결합니다

1. Supabase 프로젝트의 **Connect**에서 **Transaction pooler** 연결 문자열을 확인합니다. 로컬 입력창의 **Supabase Database URL**에 직접 넣어 저장합니다. 이 값은 로컬 Node가 `SUPABASE_DATABASE_URL`로 읽습니다. [PostgreSQL 연결 안내](https://supabase.com/docs/guides/database/connecting-to-postgres)
2. 같은 프로젝트의 URL과 서버용 Secret Key를 확인합니다. 로컬 Workers 미리보기에서 쓸 `SUPABASE_URL`과 `SUPABASE_SECRET_KEY`를 Git에서 제외한 `.dev.vars`에 준비합니다. [Supabase API Key 안내](https://supabase.com/docs/guides/api/api-keys)
3. [P12-03](https://www.studyailab.com/dev/12#P12-03)을 실행합니다. 두 Worker 설정의 `FSC_SNAPSHOT_TRANSPORT=rest`, 현재 코드가 쓰는 테이블, 로컬 PostgreSQL과 Worker HTTPS 읽기·쓰기를 확인합니다.
4. [P12-10](https://www.studyailab.com/dev/12#P12-10)에서 운영에 반영할 때는 Cloudflare 웹 Worker의 **Variables and Secrets**에 두 값을 직접 등록합니다. **Deploy**가 필요하면 대상 Worker와 공개 범위를 확인하고 승인한 뒤 진행합니다.

## 시장 요약의 재사용을 확인합니다

[P12-04](https://www.studyailab.com/dev/12#P12-04)에서 Workers가 서울 날짜별 시장 요약을 기존 Supabase에 5분간 저장하도록 적용합니다. 이 요약은 시장 지수와 등락률 순위 등 첫 화면에 표시할 자료입니다. 실제 화면에서 자료의 공식 기준일과 순위를 확인합니다. Upstash에는 다음 단계에서 브리핑을 저장합니다.
