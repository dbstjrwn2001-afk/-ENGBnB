# 3.1 배포 절차

현재 단계는 공개 개발 브랜치까지다. 개인 PC에서 실행한 임시 시연 링크는 이 PC와 터널 종료 시 중단된다.

1. Python 3.12 가상 환경에서 requirements.txt를 설치한다. 로컬 실행은 python -m streamlit run app.py를 사용한다.
2. 전용 DB와 계정 설정은 [Supabase](SUPABASE_SETUP.md)를 따른다. .streamlit/secrets.example.toml의 최상위 값을 배포 Secrets에 입력한다. 파일을 커밋하지 않는다.
3. 별도 배포 승인 후 [Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)에서 GitHub를 연결한다. 공개 저장소에서 시작하면 기본 공개이므로 비공개 소스 또는 사전에 비공개가 보장되는 경로를 먼저 확보한다. [접근 권한](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app)은 Only specific people로 제한한다. 승인 없이 초대하지 않는다.
4. feature/engbnb-v3-cloud, cloud_app.py, Python 3.12, 가능한 engbnb 하위 도메인을 선택한다. 루트 packages.txt가 Debian 한영 Tesseract를 설치한다. Windows tesserocr는 Linux에서 건너뛴다. spaCy 모델 설치를 위한 GitHub 다운로드가 필요하다.
5. WHISPER_MODEL을 비우면 녹음과 재생만 제공한다. tiny.en은 최초 인식 때 모델을 내려받고 CPU int8 2스레드로 처리한다. 앱 서버에서 처리하며 음성 인식 API로 녹음을 보내지 않는다. 메모리 부족 시 비활성화한다.
6. 배포 후 비허용 사용자 차단, 인증, 재시작 후 복원, 두 기기, 실제 OCR과 음성, AI 및 사용량을 PROJECT_STATUS.md 순서로 확인한다. 고정 주소를 확인하기 전에는 공개하지 않는다.
