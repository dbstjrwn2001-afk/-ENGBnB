# 3.1 인수인계

git clone -b feature/engbnb-v3-cloud https://github.com/dbstjrwn2001-afk/-ENGBnB.git ENGBnB 후 새 가상 환경을 만든다. .env.example을 참고하고 실제 키와 데이터는 공유하지 않는다. main은 2.0이며 3.0 복구는 별도 디렉터리에서 git worktree add --detach ../restore-30 ead5918로 한다. 다른 프로젝트를 변경하거나 앱을 공개하지 않는다. PROJECT_STATUS.md에서 미검증 항목부터 확인한다. 아래는 종전 기록이다.

# ENGBnB 3.0 팀 작업 안내

## 시작

- 작업 루트에 app.py와 requirements.txt가 있는지 확인한다. Python 3.12 환경을 만들고 README의 설치 절차를 따른다. Windows의 .venv와 모델 폴더는 새 PC에서 다시 만든다.
- git status와 git log -1로 작업자 변경과 현재 브랜치를 확인한다. 기준 버전은 4bd8b19이며 3.0 개발 브랜치는 feature/engbnb-v3-agent다. 전달받은 번들이 있다면 빈 상위 폴더에서 아래와 같이 복원한다.

```powershell
git clone -b feature/engbnb-v3-agent ./engbnb-v3.bundle ENGBnB
Set-Location ENGBnB
git remote set-url origin https://github.com/dbstjrwn2001-afk/-ENGBnB.git
git fetch origin
```

원격에 브랜치가 게시되기 전에는 번들의 로컬 브랜치에서 작업한다. 같은 PC의 기존 작업 폴더에 덮어쓰지 않는다.

## 구조와 불변 조건

- app.py의 숫자 페이지 ID와 사이드바 순서는 다르다. 이동 변경 시 check.py와 각 AppTest를 함께 확인한다.
- writing.py에서 출처와 중복 여부를 판단하고 영작 분석, 판단 접수, 개인 코치 이벤트를 추가한다. tutor.py의 learning_history는 현재 사용자 근거만 반환한다. 추천 거절과 맞춤 복습은 writing_ui.py에서 기록한다. 기존 규칙 코치와 섞지 않는다.
- storage.py는 SQLite 또는 Supabase eng_events를 사용한다. 기존 state는 최상위 ok를 연습 채점으로 해석하므로 맞춤 복습은 passed를 쓴다. schema.sql은 새 프로젝트용이다. 기존 테이블을 다시 만들거나 사용자 데이터를 초기화하지 않는다.
- 단어장 관련 저장소와 SQL은 vocab.py 및 기존 README를 확인한다. 파일에 없는 단어를 추정하지 않는다. 쉐도잉 통과는 기존 Whisper 판정을 유지한다.
- 개인 자료, DB, 접속 키, 추적 로그, 로컬 모델, 음성은 Git에 포함하지 않는다. 공개 배포나 공유 앱 재시작은 개발 브랜치 작업과 별도로 진행한다.

## 3.0 작업 순서

- memory3.py의 통계와 agent_policy.json의 수치, agent_prompt.txt의 모델 지시, tutor.py의 도구 제한, dashboard3.py의 사용자별 화면을 함께 검토한다. 개발 전 AGENT_DESIGN.md와 MEMORY_DESIGN.md를 확인한다.
- 2.0은 별도 폴더에서 git clone -b main ./engbnb-before-v3.bundle ENGBnB-restore 로 복원한다. 백업 DB는 프로젝트 밖에 보관하고 공유하지 않는다. 현재 DB를 덮어쓰지 않는다.
- 작업 완료 시 check_agent3.py, check_agent_ui.py와 check_v3_live.py를 추가 실행한다. 앱은 기존 공유 서버와 다른 포트 8530에서 로컬로만 확인한다. 새 PC는 .env.example을 참고한다. 실행 기록 암호는 매 환경에서 별도로 지정한다.

## 변경 후

가상환경에서 check_writing.py, check.py, check_grammar.py, check_vocab.py, check_vocab_ui.py, check_shadowing.py, check_sdk.py, scenarios.py를 각각 실행한다. 모델 변경 시 check_v2_live.py, check_v2_ui_live.py와 check_learning_live.py를 순차 실행한다. 로컬 모델은 같은 포트를 사용하므로 동시 실행 시 시간 제한에 주의한다. 실제 실행과 모의 검사를 구분하고 PROJECT_STATUS.md와 ROADMAP.md를 갱신한다.
