# 17장. 같은 서비스를 iPhone 앱으로 만듭니다

판본: `개발책`. [학습 계약](../../tutor/chapters/ch17/chapter.json)과 [요청문 원본](prompts.md)을 사용합니다.

## [iPhone 앱 복구 예제](https://github.com/buildyourownai-lab/vibe-coding-with-claude-code/tree/99164b2a1367638ed9c7db2399b2e1c404d25f9b/chapters/ch15/source/ai-stock-briefing/ios)

저장소 경로에는 구판 폴더 이름 `ch15`이 남아 있습니다. 현재 작업을 보관하고 링크의 `ios` 폴더만 따로 비교하세요. 상위 폴더의 웹 프로젝트나 서버로 내 작업을 교체하지 마세요.

1. GitHub에서 위 판본을 열고 저장소의 Code 메뉴에서 Download ZIP을 선택합니다. 새 폴더에 압축을 풀고 `chapters/ch15/source/ai-stock-briefing/ios`로 이동합니다.
2. 16장에서 앱용 API를 연결한 내 서버를 3000번 포트로 실행합니다. Mac의 Xcode에서 `AiStockBriefing.xcodeproj`를 엽니다. 시뮬레이터에서 디버그 앱은 `localhost:3000`으로 연결됩니다.
3. 시장과 기준일을 확인하고 SK하이닉스를 검색해 차트·공시·브리핑을 확인합니다. 출시 설정은 기본적으로 `https://stock.studyailab.com`을 사용합니다.

이 예제는 앱만 포함합니다. 웹 챗봇은 앱에 넣지 않습니다.
