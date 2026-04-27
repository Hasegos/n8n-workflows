# 🤖 n8n 자동화 워크플로우 모음

귀찮은 반복 작업을 자동으로 처리해주는 n8n 워크플로우 모음집! 🔧

## ✨ 주요 기능

+ **YouTube Shorts 자동화**: 대본 입력만으로 영상 생성 및 업로드까지 완전 자동화

+ **Flask API 서버 연동**: n8n 워크플로우와 로컬 Python 서버를 연결한 커스텀 자동화 파이프라인

+ **Docker 기반 실행**: `docker-compose`로 n8n 환경을 빠르게 구성 가능

## 📁 프로젝트 구조

```
n8n/
├── docker-compose.yml          # n8n 컨테이너 실행 설정
└── youtube_shorts/             # YouTube Shorts 자동화
    ├── README.md               # YouTube Shorts 상세 문서
    ├── shorts_api.py           # Shorts 생성 및 업로드 Flask API
    └── youtube_auth.py         # Google OAuth2 토큰 발급 스크립트
```

## 🚀 n8n 실행

```bash
docker-compose up -d
```

브라우저에서 `http://localhost:{N8N_PORT}` 접속

## 📦 자동화 목록

| 자동화 | 설명 | 폴더 |
|---|---|---|
| YouTube Shorts | 대본 기반 영상 자동 생성 및 업로드 | [`youtube_shorts/`](./youtube_shorts/README.md) |

## 🛠️ 기술 스택

+ **Workflow Engine**: n8n (Self-hosted)
+ **Container**: Docker, Docker Compose
+ **Backend**: Python, Flask

## 📬 문의

+ 이메일 : csw020106@naver.com

+ 이슈: 버그/제안은 GitHub Issues로 등록해 주세요.

+ Made with ⚡ by n8n automation