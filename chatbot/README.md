# 학생 진로 상담 봇

OpenRouter의 무료 API를 사용하는 Streamlit 챗봇입니다.

## 로컬 실행

1. Python 3.10 이상을 준비합니다.
2. 의존성을 설치합니다.

   ```bash
   pip install -r requirements.txt
   ```

3. `.streamlit/secrets.toml.example`을 `.streamlit/secrets.toml`로 복사하고 API 키를 입력합니다.
4. 실행합니다.

   ```bash
   streamlit run app.py
   ```

## Streamlit Cloud 배포

1. 이 프로젝트를 GitHub 저장소에 업로드합니다.
2. Streamlit Cloud에서 저장소와 `app.py`를 선택해 앱을 생성합니다.
3. 앱 설정의 **Secrets**에 다음 내용을 추가합니다.

   ```toml
   OPENROUTER_API_KEY = "sk-or-v1-..."
   OPENROUTER_MODEL = "openrouter/free"
   ```

4. 배포 후 앱을 실행합니다.

`OPENROUTER_MODEL`은 선택 사항이며 기본값은 `openrouter/free`입니다.
API 키는 반드시 Secrets에만 저장하고 GitHub에 커밋하지 마세요.

## 데이터 저장 방식

Streamlit Cloud의 파일 시스템은 영구 저장소가 아니므로 프로필과 상담 기록은
현재 브라우저 세션의 메모리에 저장됩니다. 앱이 재시작되거나 세션이 종료되면
초기화됩니다. 필요한 데이터는 화면의 다운로드 버튼으로 저장하세요.
