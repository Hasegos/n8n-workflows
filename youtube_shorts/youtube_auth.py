import json, os

from google_auth_oauthlib.flow import InstalledAppFlow
from dotenv import load_dotenv

load_dotenv()

# ─────────────────────────────────────────────
# 설정 상수
# ─────────────────────────────────────────────
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]  # YouTube 업로드 권한
CLIENT_SECRET = os.getenv("CLIENT_SECRET_PATH")               # Google OAuth 클라이언트 시크릿 경로
TOKEN_PATH = os.getenv("TOKEN_PATH")                          # 발급된 토큰 저장 경로

# ─────────────────────────────────────────────
# OAuth2 인증 흐름 실행
# ─────────────────────────────────────────────
# 브라우저를 열어 Google 계정 로그인 및 권한 동의 요청 (port=9000)
flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRET, SCOPES)
creds = flow.run_local_server(port=9000)

# ─────────────────────────────────────────────
# 토큰 저장
# ─────────────────────────────────────────────
# 발급된 토큰을 JSON 형식으로 저장
with open(TOKEN_PATH, "w") as f:
    f.write(creds.to_json())

print(f"토큰 저장 완료: {TOKEN_PATH}")