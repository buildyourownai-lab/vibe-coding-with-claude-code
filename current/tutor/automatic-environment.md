# 자동 환경 준비

Claude Desktop의 Code에서 기존 로컬 실습 상위 폴더나 새 폴더를 만들 부모 위치를 연 다음, [웹 준비편](https://www.studyailab.com/dev/start#automatic-environment)의 자동 환경 준비 요청문을 붙여 넣으세요. 이 요청문은 MCP 연결과 Python 준비 이전에도 쓸 수 있습니다. Code 탭 자체가 열리지 않으면 [Claude Desktop 공식 설치](https://claude.com/download)와 준비편의 첫 단계부터 확인합니다.

- **환경 준비만** 선택하면 Git 실행, 폴더 4개, MCP 연결, 1장 요청문 조회와 준비편 보고서까지 마칩니다.
- **책 끝까지 자동 실행** 선택하면 같은 준비를 마친 뒤 [자동 진행](https://www.studyailab.com/dev/tutor#automatic-run)을 시작합니다. 현재 장에서 장·PART·전권으로 이어갈 때는 실제 작업 폴더와 필요한 환경부터 확인합니다.

## 실행 환경을 실제로 확인합니다

첫 승인 전에는 Code가 여는 실습 상위 폴더, 실행 셸, 운영체제와 CPU 아키텍처, 설치 상태를 확인합니다. 실습 폴더 이름 앞뒤의 공백이나 로컬 폴더가 아닌 위치 때문에 실행하기 어렵다면 할 일 하나만 안내합니다.

| 현재 명령을 실행할 환경 | 확인 방법과 공식 설치 |
| --- | --- |
| Windows 기본 셸 | PowerShell에서 운영체제 아키텍처와 현재 프로세스 아키텍처를 구분합니다. 예를 들어 `[Runtime.InteropServices.RuntimeInformation]::OSArchitecture`를 확인합니다. Git이 없으면 x64/ARM64 중 현재 환경에 맞는 [Git for Windows 공식 설치](https://gitforwindows.org/)를 사용합니다. |
| WSL 셸 | Linux 셸의 `uname -m`과 커널 정보(`/proc/sys/kernel/osrelease` 등)에서 WSL인지를 확인합니다. 현재 배포판의 [공식 패키지 관리자 경로](https://git-scm.com/download/linux)를 사용합니다. Windows Code가 쓰는 등록과 WSL의 사용자 등록을 구분합니다. 단지 WSL이 설치돼 있다는 이유로 실행 환경을 바꾸지 않습니다. [Microsoft WSL 안내](https://learn.microsoft.com/en-us/windows/wsl/basic-commands) |
| macOS | `uname -m`으로 현재 셸을 확인합니다. Intel 결과가 나오면서 Rosetta에서 실행되는 경우 실제 하드웨어도 확인합니다. Apple 도구가 없고 필요할 때만 [Apple 명령줄 도구](https://developer.apple.com/documentation/xcode/installing-the-command-line-tools)의 `xcode-select --install` 창을 열어 독자가 승인할 수 있게 합니다. |

이미 있는 도구를 재사용하고, 새 설치가 필요하면 공식 출처·대상·권한부터 보여준 뒤 승인받습니다. 설치 화면, 관리자 인증, 로그인, 앱 재시작은 독자가 직접 처리하는 위치를 알려줍니다. 설치 명령이 끝난 것과 현재 Code 세션에서 `git --version`이 성공한 것은 따로 확인합니다.

## 폴더와 MCP를 한 번 연결합니다

새 실습 상위 폴더가 필요하면 부모 위치 안의 전체 경로를 제안하고 승인 뒤 만듭니다. 승인받은 상위 폴더에 없는 `movie-report`, `apartment-explorer`, `ai-stock-briefing`, `ai-shorts-maker`만 만듭니다. 준비의 Git 확인은 버전 실행까지만 합니다.

현재 Code와 같은 실행 환경에서 [Claude Code MCP 공식 안내](https://code.claude.com/docs/en/mcp)에 맞춰 `studyailab`을 `https://mcp.studyailab.com`에 HTTP 사용자 범위로 등록합니다. 터미널에서 해당 Claude CLI가 실제로 쓰이는 것을 확인했다면 `claude mcp add --transport http --scope user studyailab https://mcp.studyailab.com`을 사용합니다. 이름·주소·범위가 모두 맞는 등록은 재사용합니다. 이름이 같고 범위나 주소가 다르면 기존 설정을 보존하고 독자에게 해당 연결만 확인하도록 안내합니다.

`movie-report`로 Code 기본 작업 폴더를 바꾸고 이동이 실제 적용되었는지 확인합니다. 이동 적용에 다음 메시지가 필요하면 기록을 남기고 “계속”을 기다립니다. 앱 재시작으로 이전 대화가 열리지 않으면 승인한 폴더를 다시 열고 같은 웹 준비 요청문을 보냅니다. 같은 세션에서 폴더를 바꿀 수 없다면 해당 폴더를 Code에서 직접 여는 방법을 안내합니다.

**준비 완료**에는 폴더 4개, 실제 Git 버전, 지정 MCP 사용자 등록, 그리고 `movie-report`에 열린 Code에서의 성공한 조회가 필요합니다. MCP에서 `P01-01`을 조회해 돌아온 전문 `1장 시작해.`와 출처 `https://www.studyailab.com/dev/01#P01-01`을 확인합니다. 환경 준비만 요청했다면 여기서 멈춥니다. 책 끝까지 요청했다면 현재 장에서 다음 필요한 단계로 이어갑니다.

## 재시작 뒤 이어서 확인합니다

Python을 쓰기 전에는 Code의 로컬 도구로 실습 상위 폴더의 `.studyailab/environment.json`과 `.studyailab/automatic-reports/preparation.md`에 실제 확인한 결과와 다음 행동을 남깁니다. 승인받은 폴더 안에 자료를 두고, 연결된 경로나 기존 파일에 부딪히면 덮어쓰지 않습니다. 기존 기록 갱신은 같은 형식의 자동 환경 기록일 때만 원자적으로 저장합니다. 인증값과 개인 자료를 기록하거나 원격에 보내지 않습니다.

기록은 UTF-8 JSON으로 저장합니다. 기록 필드는 `schema_version: 1`, `mode: prepare 또는 book`, `platform: windows, macos 또는 wsl`, 실제 `architecture`, 현재 `stage: folders, git, mcp, restart 또는 ready`, 한 줄 `summary`입니다. 필요한 경우 실측 단계 `steps`를 추가합니다. 각 단계에는 `name`, `status: confirmed, waiting 또는 failed`, `result`, 실행한 명령이 있으면 인증값을 가린 `command`를 넣습니다. `ready`에는 실제 `git_version`, `mcp`의 `name`·`url`·`scope`, `lookup`의 실제 응답 `text`·`source`를 넣습니다.

“계속”을 받으면 기록을 참고해 현재 셸·작업 폴더와 이전에 막힌 일을 실제로 확인합니다. 버전이나 등록이 보인다고 재설치하지 않고, 조회까지 확인한 뒤 완료를 판정합니다. 공식 지원 ZIP과 Python이 준비된 뒤에는 `python3 support/studyailab.py auto-environment --bundle <manifest> --project <상위 실습 폴더>`로 기록을 확인할 수 있습니다. `--apply`는 그 기록을 검증해 준비편 보고서를 다시 만듭니다. Windows에서는 실제로 확인한 `py -3` 등의 Python 실행 명령을 사용합니다.

## 필요한 장에서 도구를 점검합니다

| 단계 | 자동 확인 범위 |
| --- | --- |
| 1장 P01-02 | [공식 Python](https://www.python.org/downloads/)의 현재 환경에 맞는 설치를 안내하고, 실습 환경에서 실제 실행과 openpyxl 가져오기를 확인합니다. 이미 있는 Python을 재사용하고 프로젝트 환경을 사용합니다. |
| 6장 P06-04 | [공식 Node.js 다운로드](https://nodejs.org/en/download)의 지원 조합과 현재 프로젝트 요구 버전을 확인합니다. 필요한 경우에만 변경하고 실제 Node·npm 실행을 확인합니다. |
| 16장 P14-02 | [공식 Android Studio 안내](https://developer.android.com/studio/install)의 지원 아키텍처, 저장 공간과 Android Emulator 호환성을 확인합니다. 현재 운영체제용 도구를 사용하며 약관·권한 확인이 필요할 때 기다립니다. |
| 17장 P15-02 | [공식 Xcode 지원 범위](https://developer.apple.com/support/xcode/)와 Mac의 실제 상태를 대조합니다. Mac이 없으면 책의 읽기 기준을 확인하고 iPhone 실행은 미확인으로 기록합니다. |
