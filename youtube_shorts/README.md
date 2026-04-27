# 🎬 YouTube Shorts 자동화

로컬 LLM이 대본을 생성하고 영상 제작부터 YouTube 업로드까지 자동으로 처리해주는 Shorts 자동화 파이프라인! 📹

## ⚙️ 영상 생성 파이프라인

```
로컬 LLM → 트렌드 키워드 기반 대본 자동 생성
   ↓
Edge TTS → 한국어 음성 생성 (.mp3)
   ↓
ffprobe → 음성 길이 측정
   ↓
SRT 자막 자동 생성
   ↓
Pexels API → 주제 관련 이미지 3장 수집 (searchKeyword 사용)
   ↓
ffmpeg → 이미지 클립 변환 (1080x1920)
   ↓
ffmpeg → xfade 트랜지션 병합
   ↓
ffmpeg → 음성 + 자막 최종 합성
   ↓
YouTube API → Shorts 업로드
```

## 🚀 실행 방법

### 1. YouTube 인증 (최초 1회)

```bash
python youtube_auth.py
```

브라우저 인증 후 `token.json` 자동 생성

### 2. API 서버 실행

```bash
python shorts_api.py
```

## 🌐 API 엔드포인트

### 헬스체크

```
GET http://host.docker.internal:5000/health
```

**응답 예시:**

```json
{"status": "ok"}
```

### YouTube Shorts 생성 및 업로드

```
POST http://host.docker.internal:5000/generate
```

> n8n 컨테이너 내부에서 호스트 PC의 Flask 서버에 접근할 때 `host.docker.internal`을 사용합니다.

**요청 예시:**

```json
[
  {
    "title": "영상 제목",
    "script": "로컬 LLM이 생성한 대본 내용입니다.",
    "searchKeyword": "Bundang apartment rebuild",
    "imagePrompt": "Modern upscale apartment complex in Korea at sunset.",
    "trendKeyword": "트렌드 키워드",
    "description": "영상 설명 #태그",
    "tags": ["태그1", "태그2"]
  }
]
```

**응답 예시:**

```json
[
  {
    "status": "success",
    "job_id": "553545d1",
    "video_path": "D:\\path\\to\\video_uploaded.mp4",
    "youtube_url": "https://www.youtube.com/shorts/VIDEO_ID",
    "video_id": "VIDEO_ID"
  }
]
```

## 🛠️ 기술 스택

+ **LLM**: 로컬 LLM (대본 자동 생성)
+ **Backend**: Python, Flask
+ **Video Processing**: ffmpeg, edge-tts
+ **External API**: Pexels API, YouTube Data API v3, Google OAuth2