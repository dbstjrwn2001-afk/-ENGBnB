# Supabase 설정

다른 서비스 DB를 공유하지 않는다. 현재 조직은 무료 활성 2개 한도에 도달했다. 전용 프로젝트를 확보하면 대상과 테이블, 백업을 확인한 뒤 빈 DB에서 schema.sql → vocabulary.sql → v3_memory.sql → supabase/migrations/20261221153223_engbnb_cloud.sql 순서로 한 번씩 실행한다. 기존 DB는 적용 이력을 대조하고 누락된 변경만 검토한다.

eng_events에는 설정과 영작·문법·음성 평가·코치 이벤트, vocab_events에는 단어장·시험·복습 기록을 저장한다. 사용자별 통계는 이벤트에서 계산한다. eng_usage는 UTC 일별 요청 수다. 인증 ID와 가입·로그인 시각은 Auth를 사용한다. eng_private는 API에 노출하지 않는다.

Email 인증과 Confirm email을 켜고 Site URL을 앱 주소로 제한한다. 가입 링크 인증 후 다시 로그인한다. [비밀번호 복구 메일](https://supabase.com/docs/guides/auth/auth-email-templates)에 {{ .Token }}을 넣는다. [기본 SMTP](https://supabase.com/docs/guides/auth/auth-smtp)는 프로젝트 팀 주소로 제한된다. 외부 테스터는 승인된 메일 발송 설정이 필요하다.

SUPABASE_URL과 SUPABASE_ANON_KEY에는 전용 주소와 publishable 키를 넣는다. ENGBNB_ALLOWED_EMAILS는 쉼표로 구분한다. 앱의 이메일 제한은 Auth 자체의 가입 제한과 별개다. 비공개 운영 전 Auth에서도 가입 대상을 제한한다.

로컬 검증은 임시 개발 환경에 @electric-sql/pglite@0.6.3 설치 후 node check_rls.mjs를 실행한다. Auth는 모의 스키마다. 실제 검증은 별도 테스트 계정 두 개로 양쪽에서 동일 ID를 저장하고 타인 행 접근 거부와 재로그인을 확인한다.

기존 SQLite는 익명 세션이라 소유자를 확인할 수 없다. 업로드하지 않는다. 복구할 때는 별도 폴더에 소스와 DB 백업을 복사해 integrity_check와 이벤트 수를 확인한다. 기존 세션과 계정은 자동 연결되지 않는다.
