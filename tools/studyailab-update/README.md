# Study AI Lab 자료 업데이트

Claude Code 사용자용 선택 기능입니다. [웹 준비편](https://www.studyailab.com/dev/start#updates)에서 배포한 판본과 SHA-256을 확인하세요. Node.js 22 이상이 필요합니다. 설치 전에 아래 소스와 변경 범위를 확인하세요.

- `node update.mjs install develop`으로 개발책을 선택합니다. 투자책은 `node update.mjs install invest`입니다. 다시 실행하면 알림을 받을 책 한 권을 바꿉니다.
- 기본 설정 폴더의 `~/.claude/settings.json`에 SessionStart 훅 하나와 `~/.claude/skills/studyailab-update/`에 스킬 및 확인 도구를 등록합니다. 기존 사용자 설정을 유지합니다. 조직에서 훅을 제한하거나 사용자 지정 경로를 쓰면 설치를 건너뛰세요.
- Claude Code를 다시 열고 `/studyailab-update`를 보내세요. 첫 세션에서 현지 날짜 기준 하루 한 번 두 책의 서명 목록을 확인합니다. 새 판본이 없으면 조용히 넘어갑니다. 확인에 실패하면 기존 파일을 사용하고 필요할 때 직접 다시 확인하세요.
- 직접 확인은 `node update.mjs check`입니다. 책과 변경 내역을 확인한 후에만 `node update.mjs apply <표시된 SHA-256 전체>`로 받습니다. 처음에는 선택한 책의 ZIP 전체를 받고 이후에도 그 책의 ZIP이 바뀌었을 때만 내려받습니다.
- `node update.mjs status`는 현재 ZIP 경로를, `node update.mjs rollback`은 직전 ZIP을 다시 선택하고 그 경로를 보여 줍니다. 파일은 `~/.studyailab/updates/` 아래에 보존합니다. 압축을 풀 때는 새 폴더를 사용하세요. MCP의 서버 판본과 기존 프로젝트에는 영향을 주지 않습니다.
- `node update.mjs disable`은 이 알림 훅만 해제합니다. 완전히 제거하려면 해제 후 위 스킬 폴더에서 이 도구가 설치한 두 파일만 삭제하세요. 이미 받은 자료는 유지됩니다.

서명된 자료 목록에는 만료일이 없습니다. 전자서명, 발행 시각, 일련번호, 승인한 판본과 파일 해시를 확인합니다. 초기 90일 제한판을 사용 중이라면 새 도구로 같은 설치 명령을 한 번 실행하세요. 기존 판본과 일치하는 도구만 교체하고 이미 받은 ZIP과 진도는 보존합니다.

실행 도구와 스킬은 자동 교체하지 않습니다. 새 설치기로 바꾸려면 기존 알림을 해제하고 기존 두 파일을 별도 보관한 뒤 새 배포본을 확인해 설치합니다. 검사는 `node --test update.test.mjs`로 실행합니다.
