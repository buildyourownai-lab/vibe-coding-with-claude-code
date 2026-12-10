# 12장 · Supabase 프로젝트와 연결값 준비

## Supabase 프로젝트를 준비합니다

1. [12장의 로컬 입력창 요청](https://www.studyailab.com/dev/12#P12-02)을 실행합니다. 이미 입력창을 열었다면 같은 창을 씁니다.
2. [Supabase Dashboard](https://supabase.com/dashboard)에 로그인합니다. 처음 실습한다면 현재 계정의 플랜·용량·비용을 확인하고 실습용 프로젝트 `ai-stock-briefing-db`를 만듭니다. 프로젝트를 만들 때 설정한 **Database password**는 프로젝트 이름과 함께 비밀번호 관리자에 저장합니다. 검증에 사용한 프로젝트는 **Seoul, South Korea**에 있습니다. 이전에 이 실습용으로 만든 프로젝트가 있다면 다시 열어 사용합니다.
3. 생성한 프로젝트가 연결 가능한 상태인지 확인합니다.

## 로컬 Node와 Workers를 연결합니다

1. Supabase 프로젝트 상단의 **Connect**를 눌러 **Connection Method → Transaction pooler**를 고릅니다. `postgresql://`로 시작하는 문자열을 복사합니다. `[YOUR-PASSWORD]`를 대괄호까지 지우고 그 자리에 프로젝트를 만들 때 설정한 **Database password**를 넣습니다. 비밀번호에 URL에서 특별한 뜻을 가진 문자가 있다면 비밀번호 부분만 퍼센트 인코딩합니다. 예를 들어 `@`는 `%40`, `#`은 `%23`, `%`는 `%25`로 씁니다. 연결 문자열 전체를 로컬 입력창의 **Supabase Database URL**에 붙여넣고 저장합니다. 자동 모드에서도 같은 칸에 넣습니다. 이 값은 로컬 Node가 `SUPABASE_DATABASE_URL`로 읽습니다. [PostgreSQL 연결 안내](https://supabase.com/docs/guides/database/connecting-to-postgres)
2. 같은 프로젝트의 `https://…supabase.co`로 표시된 **Project URL**과 **Project Settings → API Keys**의 서버용 **Secret key**를 확인합니다. 로컬 Workers 미리보기에서 쓸 `SUPABASE_URL`과 `SUPABASE_SECRET_KEY`를 Git에서 제외한 `.dev.vars`에 준비합니다. [Supabase API Key 안내](https://supabase.com/docs/guides/api/api-keys)
3. [P12-03](https://www.studyailab.com/dev/12#P12-03)을 실행합니다. 두 Worker 설정의 `FSC_SNAPSHOT_TRANSPORT=rest`, 현재 코드가 쓰는 테이블, 로컬 PostgreSQL과 Worker HTTPS 읽기·쓰기를 확인합니다.
4. [P12-10](https://www.studyailab.com/dev/12#P12-10)에서 운영에 반영할 때는 Cloudflare 웹 Worker의 **Variables and Secrets**에 두 값을 직접 등록합니다. **Deploy**가 필요하면 대상 Worker와 공개 범위를 확인하고 승인한 뒤 진행합니다.

### 기존 프로젝트의 DB 비밀번호를 잊었다면

1. 같은 Supabase 프로젝트에 연결되는 값이 이미 저장돼 있다면 다시 입력할 필요가 없습니다. 저장 여부가 헷갈리면 Claude에게 “이 프로젝트에 `SUPABASE_DATABASE_URL`이 저장되어 있고 연결되는지 값은 보여주지 말고 확인해줘”라고 요청합니다.
2. 연결값이 없다면 프로젝트를 만들 때 사용한 비밀번호 관리자를 확인합니다. Supabase는 생성한 DB 비밀번호를 다시 보여주지 않습니다.
3. 사용할 수 있는 값이 없고 이 프로젝트를 계속 써야 한다면 **Database → Settings → Reset password**에서 새 비밀번호를 정합니다. 함께 쓰는 프로젝트라면 재설정 전에 연결된 앱을 확인합니다. 이 비밀번호로 PostgreSQL에 연결하던 앱은 새 연결값으로 바꿔야 합니다. [DB 비밀번호 재설정 안내](https://supabase.com/docs/guides/database/postgres/roles#changing-your-project-password)
4. 재설정 뒤 자동 입력창에 Supabase 칸이 안 보이면 Claude에게 “기존 연결이 실패하는지 확인한 뒤, 값은 표시하지 말고 이 실습 프로젝트의 `.env.local`에서 `SUPABASE_DATABASE_URL`만 비우고 입력창을 다시 열어줘”라고 요청합니다. 새 비밀번호를 넣은 연결 문자열 전체를 입력합니다.

## 시장 요약의 재사용을 확인합니다

[P12-04](https://www.studyailab.com/dev/12#P12-04)에서 Workers가 서울 날짜별 시장 요약을 기존 Supabase에 5분간 저장하도록 적용합니다. 이 요약은 시장 지수와 등락률 순위 등 첫 화면에 표시할 자료입니다. 실제 화면에서 자료의 공식 기준일과 순위를 확인합니다. Upstash에는 다음 단계에서 브리핑을 저장합니다.
