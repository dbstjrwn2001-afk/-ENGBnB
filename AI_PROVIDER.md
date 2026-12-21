# AI 선택

- local은 setup_local_model.py와 local_model.ps1로 준비한 Qwen3 4B를 사용한다. cloud_app.py에서는 비활성화된다.
- cloudflare는 [Qwen3.8 27B](https://developers.cloudflare.com/workers-ai/models/qwen3.8-27b/)와 [Chat Completions](https://developers.cloudflare.com/workers-ai/configuration/open-ai-compatibility/)를 사용한다. CLOUDFLARE_ACCOUNT_ID와 Workers AI 전용 CLOUDFLARE_API_TOKEN을 지정한다. Free 계정임을 대시보드에서 확인한 경우에만 CLOUDFLARE_FREE_CONFIRMED=true를 설정한다.
- openai는 명시적으로 AI_PROVIDER=openai와 OPENAI_API_KEY를 설정한 경우만 사용한다. 비용 승인 전에는 켜지 않는다.

Cloudflare JSON 스키마와 Pydantic, Deep Agents 도구 호출을 모의 전송으로 확인했다. 실응답은 미검증이다. 각 외부 요청 시 사용자별 한도를 먼저 예약한다. 오류도 시도 횟수에 포함한다. SDK 자동 재시도는 0회다. 문법 검증과 재생성은 여러 번 호출될 수 있다.

실제 테스트는 전용 테스트 계정을 준비하고 .env에 설정한 뒤 python check_provider_live.py를 실행한다. 테스트 이메일과 비밀번호는 로컬 입력창에서만 입력한다. 합성 데이터와 사용량 예약을 사용한다. LangSmith는 테스트 환경에서 LANGSMITH_TRACING=true, LANGSMITH_API_KEY와 별도 프로젝트를 설정한다. 원격 실행 트리에서 모델과 도구 기록을 확인한다. 입력·출력·메타데이터 숨김으로 토큰 표시가 제한될 수 있다.
