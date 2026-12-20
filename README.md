# ENGBnB
영어 초보자를 위한 Streamlit 학습실. Python 3.12.16에서 검증했다.

## 목적별 단어 학습과 문법 학습

**단어 학습**에서 목적 카드 8개 중 하나를 고른다. 주제와 난이도, 단어 수, 유형, 중복 정책을 정하고 AI 단어장 생성을 누른다. 추가 요청은 선택이다. 표에서 검토한 뒤 저장하거나 저장하고 바로 시험 시작을 누른다. 바로 시작은 전체 범위 한영 주관식 즉시 채점이고 다른 조건은 저장 후 단어 시험에서 변경한다. 사용자 지정 카드에는 자유 주제 AI, 직접 입력, 파일 업로드가 있다.

**문법 학습**에는 grammar.psv의 19개 대분류, 60개 세부 단원, 독자적으로 작성한 예문 120개가 있다. 검색과 필터로 단원을 고르거나 맞춤 시험에서 여러 단원과 유형을 선택한다. 단원·유형별 최소 한 문제가 포함되도록 전체 문제 수를 고른다. 생성된 문제는 별도 검토 요청과 Python 검사를 거친다. 같은 모델이 검토하므로 오역이나 오채점이 남을 수 있다. 문법 결과와 재풀이는 기존 eng_events에 저장한다. 이미 저장된 문법 명칭은 유지한다. 시험 세트 자체는 현재 세션에서만 유지된다.

### 로컬 모델 사용 (Windows x64)
이 작업 PC에는 .local-llm 폴더에 Qwen3 4B Instruct 2507 Q4_K_M과 llama.cpp b13544를 설치했다. 이 폴더는 Git에 올리지 않는다. 새 PC라면 아래 가상환경 설치 후 python setup_local_model.py로 약 2.5GB의 모델과 Windows CPU 서버를 받고 검증한다. 모델 사용 조건은 [모델 배포 페이지](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF)를 참고한다.

1. 앱 폴더의 PowerShell에서 ./local_model.ps1을 실행한 채로 둔다. 서버는 127.0.0.1 포트 8589에서만 요청을 받는다.
2. 별도 터미널에서 아래 Streamlit 실행 명령을 사용한다. OPENAI_API_KEY가 있으면 OpenAI가 우선한다. ENGBNB_LOCAL=0으로 로컬 모델 사용을 끌 수 있다.
3. 로컬 모델은 단어 생성·의미 채점, 문법 추가 설명·문제 생성·검토·대체 답안 판단을 지원한다. 기존 Deep Agents 추천과 자유 영작 등은 OPENAI_API_KEY 설정을 사용한다. 로컬 CPU에서 검토를 포함한 복합 시험 생성에는 수 분 걸릴 수 있다.
4. python check_learning_live.py는 로컬 서버에 실제 요청을 보내서 단어장 생성·시험·저장, 독립적인 세 단원 탐색, 두 단원 혼합 시험 생성·오답·재풀이를 검사한다. python check_grammar.py는 60개 단원과 예문 및 7개 유형의 처리 경로를 검사한다. 유형별 구조 테스트에는 모의 모델 응답을 쓴다.

학습 범위와 구성 참고 자료는 [British Council](https://learnenglish.britishcouncil.org/free-resources/grammar/a1-a2), [Test-English](https://test-english.com/grammar-points/), [Perfect English Grammar](https://www.perfect-english-grammar.com/grammar-explanations.html), [Cambridge English Grammar in Use](https://assets.cambridge.org/052153/2892/sample/0521532892ws.pdf)다.

## 로컬 실행
PowerShell에서 이 폴더로 이동한다. 이미 .venv가 있다면 마지막 줄만 실행한다.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m streamlit run app.py
```

키와 로컬 모델 없이 실행하면 세션별 임의 식별자로 practice.db에 기록한다. 새 세션에서 이전 데이터를 복원할 수 없으며 파일에는 기록이 남는다. 개인 데모에만 사용한다.

## 3분 시연
1. 빈 로컬 데모에서 설정 → 해커톤 예시 불러오기. AI 학습 코치에서 아래 과정을 최신순으로 확인한다.
2. 한 문장 영작 → 과거 → 빈칸에 go 입력. 오답노트에서 해당 문제를 선택하고 went로 재풀이한다. 구조와 원인을 확인한 뒤 유사 문제를 만든다.
3. 스토리 영작에서 기본 글을 저장하고 첨삭한다. 그대로 재제출해 중복 보류 기록을 확인한다. 교정본 따라 말하기에서 듣기와 녹음, 연습 완료 기록을 사용한다.
4. 새 데모 세션에서 수준 진단 후 학습 리포트와 문법 지식 트리를 확인한다.

## 실행 기록과 테스트
아래 명령은 가상환경 Python으로 실행한다. scenarios.py는 OPENAI_API_KEY가 비어 있어야 한다.

- python scenarios.py — 메모리 SQLite, 동일 이벤트 중복 호출 방지와 계획 유지, 규칙 데모 9건 검증
- python check_sdk.py — 실제 create_deep_agent 그래프에서 스크립트 모델로 lookup(mastery) 호출, 현재 [true] 반환과 보류 응답 확인
- python check.py — Streamlit AppTest로 12개 메뉴, 예시 로드, 영작 오답과 재풀이, 유사 문제, 스토리 재제출과 교정본 선택 확인

|순서|입력|규칙 데모 결과|
|---|---|---|
|1–2|과거 go 두 번|첫 보류 후 A1 배열 문제|
|3|세 번째 실패|끊어 읽기 설명|
|4|네 번째 실패 후 제안 거절|현재 → 과거 계획 미적용|
|5|went 재풀이 성공|추가 개입 보류|
|6–7|교정 스토리, 중복 예시|쉐도잉 제안 후 분석 보류|
|8–9|A2로 변경 후 현재 두 번 실패|첫 보류 후 번역 문제|

예시 기록은 실제 모델의 판단이 아니다. 라이브 판단은 달라질 수 있다. 실사용 기록은 코치 메뉴에서 이벤트 ID, 근거, 도구 요약 및 승인 상태로 확인한다.

## 실서비스 연결
.env.example을 .env로 복사해 필요한 값만 채운다. Streamlit Cloud에서는 Secrets 최상위에 같은 이름으로 문자열 값을 설정한다. 키와 데이터 파일은 커밋하지 않는다.

- OPENAI_API_KEY와 OPENAI_MODEL로 임의 문장 분석과 생성, 맞춤 코치를 켠다. 첨삭과 문제 생성은 ChatOpenAI 구조화 출력, 이벤트 판단은 Deep Agents SDK가 담당한다. 학습 기록과 글이 모델에 전송되고 비용이 발생할 수 있다.
- LANGSMITH_TRACING="true", LANGSMITH_API_KEY, LANGSMITH_PROJECT를 설정하면 추적한다. 입력과 도구 출력에 개인정보가 포함될 수 있으므로 시연에는 예문을 사용한다.
- 새 Supabase 프로젝트의 SQL Editor에서 schema.sql을 한 번 실행한다. 이메일 인증을 활성화하고 SUPABASE_URL과 SUPABASE_ANON_KEY를 함께 설정한다. 사용자 세션과 RLS로 읽기 및 추가를 제한한다. 관리자 키는 사용하지 않는다. 공개 배포 전 서로 다른 두 계정으로 격리를 확인한다.
- GitHub에 이 폴더를 저장소 루트로 올린 후 Streamlit Community Cloud에서 main 브랜치의 app.py와 Python 3.12를 선택한다. 공개 AI 사용 전 인증과 비용 제한을 준비한다.

## 구조와 한계
app.py와 theme.css는 화면, lessons.py는 기존 진단·영작·지식 트리에 쓰는 22개 기초 개념과 예문, coach.py는 분석과 에이전트, storage.py는 학습 이벤트 저장 및 상태 복원을 맡는다. 한 사용자 이벤트를 모두 읽어 상태를 계산하는 소규모 시연용 구조다. 진단은 6개 영역으로 학습 순서를 정하고 수준은 사용자가 직접 설정한다. 이해도는 개념별 최근 최대 5회 정답률이다.

데모는 내장 예문과 I go home yesterday.만 분석한다. 대체 답안은 오답 처리될 수 있다. 데모 유사 문제는 같은 예문의 유형을 바꾼다. 스토리 종합 평가와 새 문장 생성은 AI 설정이 필요하다. 스토리 수정 시 최신 저장 버전을 표시하며 동일 본문은 기존 결과를 재사용한다. 에이전트 실행 중 중단된 접수 건은 자동 재시도하지 않는다.

음성은 브라우저 SpeechSynthesis를 사용한다. 영어 음성과 마이크 권한, localhost 또는 HTTPS가 필요하다. 녹음 파일은 DB에 저장하지 않는다. 실제 음성 출력과 마이크, 모바일 화면, 외부 모델 응답, LangSmith 수집, Supabase 원격 권한 및 클라우드 배포는 로컬 자동 테스트 범위 밖이다.
## Vocabulary 사용법
기존 환경에서는 먼저 이 폴더에서 다음 명령을 실행한다.

```powershell
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m streamlit run app.py
```

SQLite에서는 vocab_events가 자동 생성된다. Supabase 기존 프로젝트에는 vocabulary.sql만 한 번 적용한다. 신규 프로젝트에는 schema.sql 다음 vocabulary.sql을 적용한다. 두 테이블의 사용자별 조회 및 추가는 로그인한 사용자의 auth.uid()로 제한한다. 기존 eng_events를 변경하지 않는다. 단어장 수정·삭제와 오답 삭제는 이벤트로 기록하므로 이전 시험과 원본 이력은 남는다.

### 단어장과 시험
1. 단어 학습 → 사용자 지정 → 직접 입력에서 아래처럼 붙여넣고 입력 표 열기를 누른다. 빈 표부터 시작해도 된다. 표의 그룹 열에 원하는 이름을 입력한다. 허용 영어와 허용 한국어에는 대체 정답을 | 로 나누어 적는다. 이름을 입력하고 검토한 단어장 저장을 누른다.

```text
Day 1
book 책
take off 이륙하다
Day 2
airport 공항
passport 여권
```

2. 내 단어장에서 단어 보기를 누르면 검색, CSV 내보내기, 편집, 복제, 삭제, 과거 시험 및 개인 추천을 이용할 수 있다. 복제본은 학습 이력이 없는 새 단어장이다.
3. 시험 조건은 단어 시험에서 자유롭게 고른다. 시험 중에는 Streamlit 재실행과 메뉴 이동에도 답을 유지한다. 브라우저 새로고침 등으로 세션이 끊기면 제출 전 답변이 사라질 수 있다. SQLite 데모는 새 세션에서 이전 자료에 접근할 수 없으므로 보관할 자료는 CSV로 내보내거나 Supabase 계정을 이용한다.
4. 즉시 채점에서는 답변 제출 시 해당 문제를 잠근다. 일괄 채점에서는 최종 제출까지 답을 변경할 수 있다. 객관식은 같은 문제와 정답, 명시된 허용 답안과 쉼표·슬래시·세미콜론으로 나뉜 뜻의 중복을 제외해 2~4개 선택지를 구성한다. 미등록 동의어나 문맥에 따른 다의어까지 보장할 수 없다.
5. 응답한 고유 단어를 학습 수에 포함하며, 미응답은 제외한다. 점수는 전체 문항 중 정답 비율이다. 확인 필요 항목은 결과에서 직접 정정할 수 있다. 정정하면 통계와 오답노트를 다시 계산한다. 오답 재시험 정답은 복습 완료 상태를 바꾸지 않는다. 오답노트에서 삭제한 단어는 새 오답이 생기면 다시 등록된다.

### 파일 및 AI
- CSV와 엑셀은 시작 행, 헤더 여부와 영어·한국어·그룹 열을 선택한다. 엑셀은 한 번에 한 시트를 가져온다. TXT와 PDF는 한 줄에 한 쌍인 자료가 가장 잘 인식된다. 최대 15MB, PDF 100쪽. 복잡한 다단 표와 페이지 경계의 행은 편집 표에서 원문과 대조한다. 추출기는 LLM으로 누락된 단어나 뜻을 생성하지 않는다.
- 이미지 PDF용 선택적 OCR은 운영체제의 Tesseract와 eng, kor 언어 데이터가 필요하다. Windows에서는 tesseract가 PATH에 있고 tesseract --list-langs에 두 언어가 표시되는지 확인한다. Community Cloud용 시스템 패키지는 packages.txt에 명시했다.
- OPENAI_API_KEY 설정 시 AI 단어장 생성, 주관식 의미 채점, Deep Agents 추천을 사용할 수 있다. 생성에서 기존 단어 제외 시 현재 단어장의 영어 목록이, AI 채점에서 등록 답안과 불일치 시 문제와 답변이 전송된다. API 오류는 확인 필요로 남긴다. 단어장 생성은 1~100개로 제한하며 실제 유효 개수는 달라질 수 있다.
- 내 단어장 → 단어 보기 → 개인 복습 추천에서 요청할 때만 Deep Agents가 동작한다. 프로필과 현재 단어장, 최근 시험 이력과 반복 오답 정보를 활용한다. 조회 도구는 영역별 최대 100건을 전달한다. 수락한 복습 추천은 단어 시험에서 직접 선택한다. 새 주제 수락은 생성 설정으로만 연결한다. 기존 LangSmith 설정을 공유하며 실행 메타데이터에 이벤트 ID를 넣는다.

### 추가 검증
- python check_vocab.py는 파일 파싱, 네 시험 유형, 허용 답안, AI 오류 및 모의 철자 판정, SQLite 격리, 스크립트 모델 기반 실제 Deep Agents 도구 호출과 중복 보류를 검증한다.
- python check_vocab_ui.py는 7개 메뉴, 직접 생성과 복제, 시험 이동과 응답 유지, 일괄·즉시 채점, 재시험, 수동 완료 전환 및 정정을 확인한다.
- python check.py로 기존 학습 흐름을 다시 확인한다. 외부 모델, 원격 Supabase 권한, LangSmith 서버 수집 및 OCR 인식 품질은 별도 실환경 검증 대상이다.
