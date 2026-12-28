---
name: studyailab-update
description: Study AI Lab 자료의 새 판본을 확인하고 독자가 선택한 자료를 받거나 복구한다.
disable-model-invocation: true
---

사용자 홈의 .claude/skills/studyailab-update/update.mjs를 절대 경로로 찾아 Node.js로 실행한다.
기본 동작은 check다. check가 보여 준 책 이름, 변경 내역, 파일 크기와 저장 위치를 알리고 승인을 기다린다.
승인받은 경우에만 apply <64자리 SHA-256>을 실행한다. 판본이 달라졌으면 다시 확인한다.
status로 현재 ZIP 경로를 안내한다. 복구 요청에는 rollback, 알림 해제에는 disable을 승인 후 사용한다.
압축 해제, 설치 파일 실행, 프로젝트 덮어쓰기, 진도 변경은 하지 않는다. 서버에 있는 MCP 자료는 별도다.
