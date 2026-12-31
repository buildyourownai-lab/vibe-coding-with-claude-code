# 14장. 기획한 챗봇을 내 주식서비스에 구현합니다

판본: `개발책`. [학습 계약](../../tutor/chapters/ch14/chapter.json)과 [요청문 원본](prompts.md)을 사용합니다.

[웹 챗봇 질문 예시](service-questions.md)는 내 주식서비스의 웹 대화창에 입력하세요.

이 장은 완성 프로젝트를 제공하지 않습니다. 현재 작업을 보관한 뒤 마지막으로 정상 동작한 Git 기록과 이 장의 요청문을 비교하세요.

## 웹 챗봇 비교하기

먼저 내 프로젝트를 보관하세요. 아래 [추출 도구](extract-web.mjs)는 공개 [고정판 99164b2](https://github.com/buildyourownai-lab/vibe-coding-with-claude-code/tree/99164b2a1367638ed9c7db2399b2e1c404d25f9b/chapters/ch22/source/ai-stock-briefing)의 웹 코드와 단위 테스트를 새 폴더에만 꺼냅니다. 경로의 ch22는 구판 번호입니다. 웹 챗봇과 브리핑은 남기고 앱 전용 API는 뺍니다. [질문 목록](service-questions.md)과 src/lib/chat-tools.ts의 세 가지 조회 기능을 비교하세요.

Git과 Node.js 24가 있는 컴퓨터에서 독자 저장소를 일반 방식으로 복제하고 저장소 최상위 폴더로 이동하세요. 이미 복제했다면 그 폴더에 `current/chapters/ch14/extract-web.mjs`가 있는지 확인하고 추출 명령부터 실행하세요. 도구가 없으면 최신판을 새 위치에 복제하세요. 이 도구는 Git 이력을 읽으므로 ZIP이나 최신 커밋만 받은 폴더에서는 사용할 수 없습니다.

**아래 명령은 한 줄씩 실행하세요. 오류가 나면 멈추고, 다음 폴더로 이동하거나 설치를 계속하지 마세요.**

~~~sh
git clone https://github.com/buildyourownai-lab/vibe-coding-with-claude-code.git
cd vibe-coding-with-claude-code
node current/chapters/ch14/extract-web.mjs ../compare-ch14
~~~

새 폴더를 만들었다는 메시지와 경로를 확인한 뒤에만 계속하세요.

~~~sh
cd ../compare-ch14
npm ci --no-fund --no-audit
npm test
npm run lint
npm run build
~~~

대상 폴더가 이미 있으면 추출을 중단합니다. 새 이름으로 바꿀 때는 위 추출 명령과 바로 다음 이동 명령에 같은 경로를 쓰세요. 설치에는 인터넷이 필요합니다. 단위 테스트와 빌드에는 실서비스 인증값을 입력하지 않습니다.

추출 도구는 src/lib/fsc.ts의 금융위원회 시세·지수·상장종목 주소를 V3로 바꾸고 package.json에는 로컬 실행·검사에 필요한 명령만 남깁니다. Android·iPhone 프로젝트, 예전 문서와 배포 설정은 가져오지 않습니다. **이 폴더는 로컬 비교용입니다.** 내 프로젝트의 12장 Cloudflare 설정과 서버 연결을 유지하세요. 실제 자료와 응답은 내 서비스에서 별도로 확인하세요.

공시가 빠졌다면 종목 검색과 공시 조회를 따로 확인하세요. OpenDART 응답 코드가 `020`이면 요청 한도에 도달한 것입니다. 재시도를 멈추고 이미 확인한 종목과 가격 기준일을 기록하세요. 한도가 복구된 뒤 공시 제목·접수일·원문 링크를 확인할 때까지 이 항목은 미확인으로 둡니다.
