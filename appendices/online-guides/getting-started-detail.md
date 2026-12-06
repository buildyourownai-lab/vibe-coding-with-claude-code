# Claude Desktop·Git 설치와 첫 로그인

## 시작하기 전에 요금제를 확인합니다

Claude Desktop의 설치와 Claude Code의 이용 조건은 구분해야 합니다.
앱은 무료로 설치할 수 있지만, **이 책의 실습에는 Claude Code를 사용할 수
있는 요금제**가 필요합니다.

요금제의 포함 범위는 바뀔 수 있으므로 결제하기 전에 아래 공식 요금 페이지에서 Claude Code가 포함되는지 확인합니다.
처음부터 상위 플랜을 선택하기보다, 사용할 수 있는 기능과 사용량을
확인하고 시작합니다.

요금제와 제공 기능, 사용량 정책은 바뀔 수 있습니다. 결제하기 전에 공식
요금 페이지에서 현재 Claude Code가 포함된 개인용 플랜을 확인합니다.

> [!원칙]
> **공식 요금 페이지**
>
> `https://claude.com/pricing`

![화면 준비-1 | claude.com/pricing의 개인용 플랜 카드 --- 무료 플랜에는 없고 유료 플랜 목록에는 Includes Claude Code가 있는지 확인합니다.](https://www.studyailab.com/develop/guides/getting-started/screen-prep-01-claude-plan.png)

Claude Code에는 사용량 한도가 있습니다. 한도에 도달하면 화면에
안내된 재사용 시점을 확인하고 기다렸다가 작업을 이어갑니다.

> [!주의]
> **추가 설정은 지금 필요하지 않습니다**
>
> 인터넷에는 별도의 개발자용 설정이나 결제 방법을 안내하는 글도 있지만,
> **이 책의 첫 실습에는 필요하지 않습니다.**
>
> 지금은 Claude Code를 사용할 수 있는 요금제만 준비합니다.
>
> **추가 비용이 생길 수 있는 기능은 실제로 필요해질 때 확인한 뒤
> 사용합니다.**

뒤에서는 GitHub, Cloudflare Workers, Supabase, Google Cloud 같은 서비스도 사용합니다.
이 책의 실습은 **개인 계정**을 기준으로 진행합니다.

실습 전체가 무료인 것은 아닙니다. Claude Code 요금제와 별도로, 19장에서 이미지와 영상을 만들 때 Google Flow의 이용 조건과 생성 크레딧을 확인합니다. Gemini 등 외부 서비스의 비용과 사용량 한도도 각각 확인합니다. 처음부터 모두 결제하지 않고, 필요한 장에 도착했을 때 현재 조건과 예산을 보고 결정합니다.

Claude Code를 사용할 수 있는 요금제를 확인했다면 이제 설치를 시작합니다.

---

## Claude Desktop을 설치합니다

웹 브라우저에서 Anthropic의 공식 Claude 다운로드 페이지로 이동합니다.

> [!원칙]
> **공식 다운로드**
>
> `https://claude.com/download`

![Claude 다운로드 QR](https://www.studyailab.com/develop/guides/getting-started/03-claude-download-qr.svg)

> [!주의]
> **QR 코드는 공식 페이지를 확인할 때 사용하세요. 실제 설치는 이 책을
> 실습할 컴퓨터에서 진행합니다.**

Windows를 사용한다면 Windows용을, Mac을 사용한다면 macOS용을 선택합니다.
사용하는 컴퓨터에 맞는 설치 파일을 선택합니다. 이 문서의 과거 화면과 현재 설치 조건은 다를 수 있습니다.

설치가 끝나면 Claude Desktop을 실행합니다.

![화면 준비-2 | claude.com/download의 Desktop 자리 --- Windows용과 macOS용 설치 파일을 같은 자리에서 내려받을 수 있는지 확인합니다.](https://www.studyailab.com/develop/guides/getting-started/screen-prep-02-claude-download.png)

> [!주의]
> **책과 화면 모양이 조금 달라도 괜찮습니다**
>
> 이 책에는 Windows와 macOS에서 촬영한 화면이 함께 나옵니다. 또한
> Claude Desktop과 Claude Code는 계속 업데이트되므로 버튼 모양이나
> 위치가 책과 조금 다를 수 있습니다.
>
> 운영체제에 따라 실제 조작이 달라지는 곳은 본문에서 각각 안내합니다.
> 별도 안내가 없다면 현재 사용 중인 운영체제와 Claude Desktop의 Code
> 탭에서 그대로 진행하면 됩니다.

---

## Claude에 로그인합니다

Claude Desktop을 실행하면 로그인이 필요합니다.

기존 계정이 있다면 로그인하고, 처음 사용하는 경우에는 화면 안내에 따라
계정을 준비합니다.

로그인이 끝나면 화면 왼쪽 위에서 **Code**를 선택합니다. 그 옆에는 일반
대화로 이동하는 항목도 함께 보입니다.

![화면 준비-3 | Claude Desktop에 로그인한 직후의 첫 화면 --- 왼쪽 위에 대화하는 자리와 Code를 고르는 자리가 있는지 확인합니다.](https://www.studyailab.com/develop/guides/getting-started/screen-prep-03-claude-first-screen.png)

**Code**를 눌렀을 때 유료 플랜 안내가 나오면 먼저 요금제를 준비한
계정으로 로그인했는지 확인합니다. 계정이 맞는데 이용 가능한 플랜이
없다면 앞의 요금 페이지를 확인한 뒤 Claude Desktop을 다시 실행합니다.

웹 브라우저에서 로그인을 요구하면 안내에 따라 완료한 뒤 Claude Desktop을
다시 실행합니다.

회사나 조직에서 제공하는 환경은 화면이나 기능이 다를 수 있습니다. 이
책에서는 **일반 사용자가 직접 사용하는 환경**을 기준으로 설명합니다.

---

## Git을 사용할 수 없을 때 설치합니다

앞으로 잘되던 상태를 기록하고, 무엇이 바뀌었는지 비교하고, 필요할 때
이전 상태로 되돌리기 위해 **Git**을 사용합니다.

준비편 2단계에서 Claude가 Git을 실제로 실행할 수 있는지 확인합니다. 이미 실행된다면 설치는 건너뜁니다.

> [!원칙]
> **공식 다운로드**
>
> `https://git-scm.com/downloads`

![Git 다운로드 QR](https://www.studyailab.com/develop/guides/getting-started/04-git-download-qr.svg)

> [!주의]
> **QR 코드는 공식 페이지를 확인할 때 사용하세요. 실제 설치는 이 책을
> 실습할 컴퓨터에서 진행합니다.**

![화면 준비-4 | git-scm.com/downloads로 열리는 Git 공식 설치 페이지 --- 운영체제 줄에서 자기 운영체제를 골라 내려받을 수 있는지 확인합니다.](https://www.studyailab.com/develop/guides/getting-started/screen-prep-04-git-download.png)

운영체제에 따라 준비 방법이 다릅니다.

**Windows**에서는 Code 탭이 Git 설치를 요구하거나 준비편 2단계에서 Git을 사용할 수 없다고 확인된 경우 [Windows용 공식 설치 파일](https://git-scm.com/install/windows)을 실행합니다. 설치 항목은 기본값으로 진행합니다.

**Mac**에서는 준비편 2단계에서 Git을 사용할 수 없다고 확인된 경우에만 P-PREP-03을 보내고 macOS 설치 창에서 개발자 도구 설치를 승인합니다.

설치가 끝나면 Claude Desktop을 완전히 종료했다가 다시 열고, 같은 실습 폴더에서 P-PREP-02로 확인합니다. 프로젝트를 Git으로 처음 기록하는 작업은 5장에서 합니다.

---

## 작업 폴더를 만들고 Code 탭에서 엽니다

Windows에서는 파일 탐색기 주소창에 `%USERPROFILE%`을 입력하고 Enter를 누릅니다. Mac에서는 Finder에서 **이동 → 홈**을 선택합니다. 그 아래에 `dev-book-practice`처럼 원하는 이름으로 빈 폴더를 만듭니다. OneDrive나 iCloud Drive, 기존 프로젝트 저장소에 속하지 않는 위치를 사용합니다.

![사용자 폴더 아래에 책의 작업 공간을 만듭니다](https://www.studyailab.com/develop/guides/getting-started/screen-prep-05-work-folder.png)

Claude Desktop 왼쪽 위에서 **Code**를 선택합니다. 작업 환경이 **로컬**인지 확인하고 폴더 버튼에서 **폴더 열기…**를 눌러 방금 만든 폴더를 선택합니다.

![Code 탭의 로컬 환경에서 작업 폴더를 선택합니다](https://www.studyailab.com/develop/guides/getting-started/screen-prep-06-code-work-folder.png)

입력창 아래의 모드 목록에서 **수동**을 선택합니다. 이름이 달라졌다면 파일 변경이나 명령 실행 전에 사용자에게 묻는 항목을 고릅니다. 비밀번호나 추가 인증은 공식 화면에서 직접 처리합니다.

![작업 내용을 확인한 뒤 허용하는 수동 모드를 선택합니다](https://www.studyailab.com/develop/guides/getting-started/screen-prep-08-manual-mode.png)

이 사진들은 촬영 당시의 화면입니다. 현재 메뉴가 다르면 해당 버튼의 역할과 선택한 폴더 경로를 확인합니다.

## 폴더와 Git 실행을 확인합니다

[준비편 2단계](https://www.studyailab.com/dev/start#preparation-requests)에서 **P-PREP-02**를 복사해 Code 탭에 보냅니다. 폴더가 맞고 Git을 실행할 수 있으면 3단계로 갑니다. Git을 사용할 수 없으면 같은 단계의 **Git을 사용할 수 없을 때**의 안내를 적용합니다.
