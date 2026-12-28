## 인증키를 입력할 때

튜터와 자동 실행 모두 해당 키가 실제로 필요한 단계에서 입력을 안내합니다. 이미 사용할 수 있는 값은 다시 묻지 않습니다.

빠진 키가 있으면 Claude가 그 자리에서 **공식 자료 준비 → 입력창 실행 → 브라우저 열기**까지 합니다. 독자는 공식 서비스에서 키를 발급받고 입력창에 넣습니다.

1. 공식 체크섬과 일치하는 지원 파일을 재사용합니다. 이전 입력창에서 저장할 때 403이 났거나 지원 파일이 최신 체크섬과 다르면, Claude가 아래 공개 파일 두 개를 임시 작업 폴더에 직접 받고 새 입력창을 엽니다. 지원 파일이 처음 필요한 경우에도 같은 방법으로 받습니다. 다운로드는 macOS의 `curl -fL` 또는 Windows의 `curl.exe -fL`을 사용할 수 있습니다. 공개 자료 다운로드를 독자의 별도 할 일로 돌리거나 “지원 파일 받아줘”를 다시 요구하지 않습니다. 파일 크기가 헤더에 없어도 정상 다운로드와 SHA-256을 확인하면 됩니다.
   - ZIP: https://www.studyailab.com/downloads/studyailab/studyailab-develop-support.zip
   - 체크섬: https://www.studyailab.com/downloads/studyailab/studyailab-develop-support.zip.sha256.json
2. 완료된 다운로드의 SHA-256을 체크섬의 `archive_sha256`과 대조합니다. 일치하면 임시 폴더에 풀고 1장에서 준비한 Python 3.10 이상에서 `python3 support/local-key-entry.py --chapter 06 --workspace <현재 실습 프로젝트 절대 경로>`를 백그라운드로 실행합니다. 현재 장 번호를 쓰고 Windows에서는 실제 확인한 Python 명령을 사용합니다. 작업 폴더는 `apartment-explorer` 또는 `ai-stock-briefing` 자체입니다.
3. 도구가 출력한 로컬 주소가 열리는지 먼저 확인합니다. 그 뒤 입력창을 열어 둔 사실과 필요한 키만 안내하고 **“계속”**을 기다립니다. 창 열기에 실패하면 같은 로컬 링크를 보여줍니다. 실제 다운로드나 실행이 실패한 경우에만 막힌 조치 하나를 안내합니다.

- 6장은 실거래가 인증키와 Kakao REST API 키, 9장은 금융위원회 API용 공공데이터포털 키, 10장은 OpenDART 키, 11장은 Gemini 키, 12장은 Supabase Database URL과 Upstash REST URL·Token을 받습니다. 6장 실거래가 키는 `MOLIT_SERVICE_KEY`이고 `DATA_GO_KR_SERVICE_KEY`는 9장 금융위원회 키입니다. 두 프로젝트에 같은 변수명을 적용하지 않습니다. 기존 프로젝트 설정이 책과 다르면 프로젝트가 읽는 이름부터 확인해 맞춥니다.
- 입력창은 이 컴퓨터의 loopback 주소에서만 열고 저장 대상은 Git에서 제외된 프로젝트의 서버 전용 로컬 설정으로 한정합니다. 대화, 명령 인자, 로그 또는 원격 자료 서버에 실제 값을 전달하지 않습니다. 배포용 키는 Cloudflare의 해당 Worker의 공식 Secret 입력 화면에서 독자가 직접 등록합니다.
- 입력창에는 값마다 공식 서비스 링크와 복사 위치가 나옵니다. 12장에서는 Supabase의 **Connect → Transaction pooler**에서 받은 문자열의 `[YOUR-PASSWORD]`를 대괄호까지 지우고 DB 비밀번호로 바꿔 전체 문자열을 붙여넣도록 합니다. 처음 실습용 프로젝트를 만들 때는 그 비밀번호를 프로젝트 이름과 함께 저장하도록 안내합니다. 저장된 값이 있으면 로컬에서 연결을 확인합니다. 비밀번호를 잊었거나 재설정 후 해당 칸이 보이지 않으면 [12장 연결 안내](https://www.studyailab.com/dev/resources/setup/database)의 복구 순서를 사용합니다.
- 독자가 저장하고 **“계속”**이라고 하면 현재 프로젝트에서 실제로 읽거나 사용할 수 있는지 확인합니다. 값이나 원문 응답의 민감한 부분을 보여주지 않고 설정 여부와 확인 결과만 안내합니다. 입력창을 열 수 없다면 이유와 로컬에서 직접 입력할 위치 한 곳을 알려줍니다.
