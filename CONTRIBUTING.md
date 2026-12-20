# ENGBnB 공동 개발

GitHub 초대를 수락한 뒤 Windows PowerShell에서 작업한다. Python 3.12와 Git이 필요하다.

```powershell
git clone https://github.com/dbstjrwn2001-afk/-ENGBnB.git ENGBnB
Set-Location ENGBnB
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Codex에서는 복제한 ENGBnB 폴더를 연다. AI 모델과 Supabase 연결은 [README](README.md)를 참고한다.

## 기능별 작업

1. 작업 전 담당할 파일과 기능을 팀원에게 알린다. 공통 진입점 app.py 변경은 미리 조율한다.
2. main에서 최신 코드를 받고 기능별 브랜치를 만든다.

```powershell
git switch main
git pull --ff-only origin main
git switch -c feature/grammar-search
```

3. 변경 후 관련 테스트를 실행한다. 아래는 문법 변경 예시다.

```powershell
.\.venv\Scripts\python.exe check_grammar.py
.\.venv\Scripts\python.exe check.py
git status --short
git add grammar_ui.py
git diff --cached
git commit -m "문법 검색 개선"
git push -u origin feature/grammar-search
```

4. GitHub에서 main을 대상으로 Pull Request를 열고 변경점과 테스트 결과를 적는다. 팀원 검토 후 병합한다.

이 저장소는 공개다. API 키, 개인 학습 데이터, 녹음, 비밀번호, 임시 공유 주소를 코드·이슈·PR에 올리지 않는다. 각자 .env를 만들고 .env.example에는 변수명과 공개 기본값만 둔다.
