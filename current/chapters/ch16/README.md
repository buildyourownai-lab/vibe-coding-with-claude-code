# 16장. 만든 서비스를 Android 앱으로 만듭니다

판본: `개발책`. [학습 계약](../../tutor/chapters/ch16/chapter.json)과 [요청문 원본](prompts.md)을 사용합니다.

## [Android 앱 복구 예제](https://github.com/buildyourownai-lab/vibe-coding-with-claude-code/tree/99164b2a1367638ed9c7db2399b2e1c404d25f9b/chapters/ch14/source/ai-stock-briefing/android)

저장소 경로에는 구판 폴더 이름 `ch14`이 남아 있습니다. 현재 작업을 보관하고 링크의 `android` 폴더만 따로 비교하세요. 상위 폴더의 웹 프로젝트나 서버로 내 작업을 교체하지 마세요.

1. GitHub에서 위 판본을 열고 저장소의 Code 메뉴에서 Download ZIP을 선택합니다. 새 폴더에 압축을 풀고 `chapters/ch14/source/ai-stock-briefing/android`로 이동합니다.
2. 15장 계획을 바탕으로 16장에서 앱용 API를 연결한 내 서버를 3000번 포트로 실행합니다. Android Studio에서 `android` 폴더를 엽니다. 에뮬레이터에서 디버그 앱은 `10.0.2.2:3000`으로 연결됩니다.
3. 시장과 기준일을 확인하고 SK하이닉스를 검색해 차트·공시·브리핑을 확인합니다. 출시 설정은 기본적으로 `https://stock.studyailab.com`을 사용합니다.

이 예제는 앱만 포함합니다. 웹 챗봇은 앱에 넣지 않습니다.

## 앱용 API와 웹 서버 비교하기

먼저 내 프로젝트를 보관하세요. 아래 [추출 도구](extract-web.mjs)는 공개 [고정판 99164b2](https://github.com/buildyourownai-lab/vibe-coding-with-claude-code/tree/99164b2a1367638ed9c7db2399b2e1c404d25f9b/chapters/ch22/source/ai-stock-briefing)의 웹 코드와 단위 테스트를 새 폴더에만 꺼냅니다. 경로의 ch22는 구판 번호입니다. 웹 챗봇과 브리핑을 유지하고 시장·검색·종목·공시용 API 네 개를 포함합니다. src/app/api/mobile의 경로와 내 서버 응답을 비교하세요. 앱에는 웹 챗봇을 연결하지 않습니다.

Git과 Node.js 24가 있는 컴퓨터에서 독자 저장소를 일반 방식으로 복제하고 저장소 최상위 폴더로 이동하세요. 이미 복제했다면 그 폴더에 `current/chapters/ch16/extract-web.mjs`가 있는지 확인하고 추출 명령부터 실행하세요. 도구가 없으면 최신판을 새 위치에 복제하세요. 이 도구는 Git 이력을 읽으므로 ZIP이나 최신 커밋만 받은 폴더에서는 사용할 수 없습니다.

**아래 명령은 한 줄씩 실행하세요. 오류가 나면 멈추고, 다음 폴더로 이동하거나 설치를 계속하지 마세요.**

~~~sh
git clone https://github.com/buildyourownai-lab/vibe-coding-with-claude-code.git
cd vibe-coding-with-claude-code
node current/chapters/ch16/extract-web.mjs ../compare-ch16
~~~

새 폴더를 만들었다는 메시지와 경로를 확인한 뒤에만 계속하세요.

~~~sh
cd ../compare-ch16
npm ci --no-fund --no-audit
npm test
npm run lint
npm run build
~~~

대상 폴더가 이미 있으면 추출을 중단합니다. 새 이름으로 바꿀 때는 위 추출 명령과 바로 다음 이동 명령에 같은 경로를 쓰세요. 설치에는 인터넷이 필요합니다. 단위 테스트와 빌드에는 실서비스 인증값을 입력하지 않습니다.

추출 도구는 src/lib/fsc.ts의 금융위원회 시세·지수·상장종목 주소를 V3로 바꾸고 package.json에는 로컬 실행·검사에 필요한 명령만 남깁니다. Android·iPhone 프로젝트, 예전 문서와 배포 설정은 가져오지 않습니다. **이 폴더는 로컬 비교용입니다.** 내 프로젝트의 12장 Cloudflare 설정과 서버 연결을 유지하세요. 실제 자료와 응답은 내 서비스에서 별도로 확인하세요.
