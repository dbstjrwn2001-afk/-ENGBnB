# 3.1 시연

로컬 AI에서 여행 영어를 목표로 설정하고 experience를 두 번 틀린 뒤 I go to school yesterday. 와 I eat pizza last night. 를 직접 영작한다. Agent Activity에서 learning_history와 get_wrong_vocabulary를 확인하고 새 과거형 문장으로 개선을 확인한다. check_v3_live.py로 재현한다. 로컬 시연과 클라우드 검증은 구분한다.

# ENGBnB 3.0 시연 안내

## 단어와 영작을 하나의 문제로 연결하는 시연

여행 영어를 학습 목표로 등록한다. 단어장에 experience와 경험을 등록하고 같은 단어로 두 번 시험을 치른다. 오답으로 제출하고 미완료 상태로 둔다. 단어장 시험은 수동으로 시작한다.

문장 분석에서 각각 I go to school yesterday. 와 I eat pizza last night. 를 제출한다. 홈의 추천에서 단원명, 오답 단어와 실제 교정문을 대조한다. 새 문제는 매번 달라질 수 있다. 실측한 한 답은 I had a wonderful experience at the airport when I arrived. 였다.

사용자가 원하는 방식으로 복습하고 독립적인 과거 문장 두 개를 쓴다. 리포트와 홈에서 개선과 개입 보류를 확인한다. 설정의 Agent Activity에서 실행한 이력 조회와 단어 조회를 확인한다. 별도 테스트 계정으로 추천 거절과 다음 영작에서의 보류도 보여준다. 로컬에서 직접 검증할 때는 python check_v3_live.py를 사용한다.

## 2.0 호환 시연

## 내가 쓴 영어가 나의 교재가 된다

학습자가 방금 쓴 문장을 다음 수업의 근거로 쓴다. 직접 작성한 문장에서만 증거를 모으고, 개입할 근거가 있으면 Deep Agents가 학습 이력을 조회한다. 모델은 연습, 설명, 보류 중 하나를 판단한다. 연속 실패 때는 이전 설명과 다른 대조 방식으로 안내한다. 앱은 교재에서 해당 개념을 가져오며 새 문제는 별도 LLM 요청으로 생성한다.

## 실제 시연

1. README의 로컬 모델과 앱을 실행하고 설정에서 목표를 여행 영어 · 공항으로 저장한다.
2. 문장 분석에서 I go to school yesterday. 를 직접 영작으로 제출한다. 같은 문장을 다시 제출한 뒤 분석 이력과 판단 기록을 확인한다.
3. I eat pizza last night. 를 제출하고 홈의 내 문장으로 복습을 연다. 오늘의 추천 학습에서 원문을 고치고 새 상황의 문장도 쓴다.
4. 새 영작으로 개선 확인을 누르고 I watched a movie yesterday. 와 We played tennis last Sunday. 를 따로 제출한다. 리포트의 과거 행에서 복습과 새 영작 결과를 비교한다.
5. 별도 세션에서 세 번째 오류를 제출하거나 설정에서 목표를 취업 면접 영어로 바꿔 본다. 추천을 숨기면 동일한 목표와 단원에서 자동 개입을 보류한다.

## 평가표

| 시나리오 | 관찰 항목 | 검사 |
|---|---|---|
| 1 반복 오류 | 과거 오류 두 건과 새 문제, learning_history 호출 | check_v2_live.py |
| 2 불필요한 개입 방지 | 정확한 세 문장에서 에이전트 호출 0회 | check_v2_live.py 및 check_writing.py |
| 3 중복 | 같은 원문 재사용과 표본 수 유지 | check_v2_live.py |
| 4 반복 실패 | 세 번째 오류에서 원문과 교정문 대조 | check_v2_live.py |
| 5 거절 | 다음 오류에서 같은 목표의 추천 보류 | check_v2_live.py |
| 6 목표 변경 | 여행과 면접의 문제 내용 비교 | check_v2_live.py 출력도 직접 검토 |
| 7 개선 | 두 종류의 재풀이 후 새 문장 두 건과 리포트 | check_v2_ui_live.py |
| 8 근거 부족 | 첫 문장 수준 보류와 미사용 단원 | check_v2_live.py 및 리포트 |

설정에서 권한을 확인한 뒤 Agent Activity를 열 수 있다. 추천 근거와 실행 여부, 참조 ID, 도구 이름을 확인한다. LangSmith 추적은 README 설정을 따르며 실제 영작이 포함될 수 있다. 제출 시에는 합성 문장과 테스트 전용 계정을 쓴다. 기존 해커톤 예시 불러오기는 규칙 데모다.
