import subprocess, os, uuid, json
import urllib.request
import urllib.parse

from flask import Flask, request, Response
from dotenv import load_dotenv
from datetime import datetime
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

app = Flask(__name__)
load_dotenv()

# ─────────────────────────────────────────────
# 설정 상수
# ─────────────────────────────────────────────
WORK_DIR = os.getenv("WORK_DIR")
PEXELS_API_KEY = os.getenv("PEXELS_API_KEY") 
TOKEN_PATH = os.getenv("TOKEN_PATH")
CLIENT_SECRET_PATH = os.getenv("CLIENT_SECRET_PATH")
os.makedirs(WORK_DIR, exist_ok=True)

# ─────────────────────────────────────────────
# 유틸리티
# ─────────────────────────────────────────────
def json_response(data, status=200):
    """한글 포함 JSON 응답 반환 (latin-1 인코딩 오류 방지)"""
    return Response(
        json.dumps(data, ensure_ascii=False),
        status=status,
        mimetype='application/json; charset=utf-8'
    )

# ─────────────────────────────────────────────
# YouTube 인증 및 업로드
# ─────────────────────────────────────────────
def get_youtube_client():
    """token.json 로드 후 YouTube API 클라이언트 반환 (만료 시 자동 갱신)"""
    with open(TOKEN_PATH, "r") as f:
        token_data = json.load(f)

    creds = Credentials(
        token=token_data.get("token"),
        refresh_token=token_data.get("refresh_token"),
        token_uri=token_data.get("token_uri"),
        client_id=token_data.get("client_id"),
        client_secret=token_data.get("client_secret"),
        scopes=token_data.get("scopes")
    )

    # 토큰 만료 시 자동 갱신 후 저장
    if creds.expired and creds.refresh_token:
        creds.refresh(Request())
        with open(TOKEN_PATH, "w") as f:
            f.write(creds.to_json())

    return build("youtube", "v3", credentials=creds)

def upload_to_youtube(video_path, title, description, tags):
    """YouTube Shorts 업로드. 제목에 #Shorts 자동 추가. video_id 반환"""
    youtube = get_youtube_client()

    body = {
        "snippet": {
            "title": title[:90] + " #Shorts",          # YouTube 제목 100자 제한
            "description": description + "\n\n#Shorts", # 설명에도 #Shorts 추가
            "tags": tags + ["Shorts"],
            "categoryId": "25"                          # 뉴스/정치 카테고리
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False
        }
    }

    # resumable 업로드 (대용량 파일 안정적 처리)
    media = MediaFileUpload(video_path, mimetype="video/mp4", resumable=True)
    req = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media
    )

    # 청크 단위 업로드 완료까지 반복
    response = None
    while response is None:
        status, response = req.next_chunk()

    return response.get("id")

# ─────────────────────────────────────────────
# SRT 자막 생성
# ─────────────────────────────────────────────
def make_srt(script, duration, srt_path):
    """
    대본을 어절 단위로 분할해 SRT 자막 생성.
    chunk_display_width(28) 기준으로 청크 분할,
    line_break_width(14) 초과 시 2줄로 분리.
    """
    words = script.split()
    chunks = []
    current = ""
    for word in words:
        # 현재 청크에 단어 추가 가능하면 이어붙이기
        if len(current) + len(word) + 1 <= 28:
            current += (" " + word if current else word)
        else:
            if current:
                chunks.append(current)
            current = word
    if current:
        chunks.append(current)

    total = len(chunks)
    per = duration / total if total > 0 else duration  # 청크당 표시 시간

    with open(srt_path, "w", encoding="utf-8") as f:
        for i, chunk in enumerate(chunks):
            start = i * per
            end = (i + 1) * per
            f.write(f"{i+1}\n")
            f.write(f"{fmt_time(start)} --> {fmt_time(end)}\n")
            # 14자 초과 시 중간에서 줄바꿈 (2줄 표시)
            if len(chunk) > 14:
                mid = len(chunk) // 2
                chunk = chunk[:mid] + "\n" + chunk[mid:]
            f.write(f"{chunk}\n\n")

def fmt_time(s):
    """초(float) → SRT 시간 형식 (HH:MM:SS,mmm) 변환"""
    h = int(s // 3600)
    m = int((s % 3600) // 60)
    sec = int(s % 60)
    ms = int((s % 1) * 1000)
    return f"{h:02}:{m:02}:{sec:02},{ms:03}"

# ─────────────────────────────────────────────
# Pexels 이미지 다운로드
# ─────────────────────────────────────────────
def download_pexels_images(keyword, paths):
    """
    Pexels API로 키워드 검색 후 portrait 이미지 순차 다운로드.
    검색 실패 시 fallback 키워드(soccer/news/background) 순차 시도.
    모든 시도 실패 시 검정 배경 이미지로 대체.
    """
    encoded = urllib.parse.quote(keyword)
    url = f"https://api.pexels.com/v1/search?query={encoded}&per_page=10&orientation=portrait"
    req = urllib.request.Request(url, headers={
        "Authorization": PEXELS_API_KEY,
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    })

    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read())
        photos = data.get("photos", [])
    except Exception as e:
        print(f"[Pexels] 검색 실패: {e}")
        photos = []

    # 검색 결과 없으면 fallback 키워드로 재시도
    if not photos:
        for fq in ["soccer", "news", "background"]:
            try:
                encoded2 = urllib.parse.quote(fq)
                url2 = f"https://api.pexels.com/v1/search?query={encoded2}&per_page=10&orientation=portrait"
                req2 = urllib.request.Request(url2, headers={
                    "Authorization": PEXELS_API_KEY,
                    "User-Agent": "Mozilla/5.0"
                })
                with urllib.request.urlopen(req2, timeout=30) as r2:
                    data2 = json.loads(r2.read())
                photos = data2.get("photos", [])
                if photos:
                    break
            except Exception:
                continue

    # 이미지 순차 다운로드 (실패 시 다음 결과로 시도)
    idx = 0
    for path in paths:
        success = False
        while idx < len(photos) and not success:
            try:
                img_url = photos[idx]["src"]["portrait"]
                idx += 1
                dl_req = urllib.request.Request(img_url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(dl_req, timeout=15) as r:
                    with open(path, "wb") as f:
                        f.write(r.read())
                success = True
            except Exception:
                continue

        # 모든 시도 실패 → 검정 배경 이미지 생성
        if not success:
            subprocess.run([
                "ffmpeg", "-y",
                "-f", "lavfi", "-i", "color=c=black:size=1080x1920:rate=25",
                "-t", "1", "-vframes", "1", path
            ], capture_output=True, timeout=30)

# ─────────────────────────────────────────────
# 임시 파일 정리
# ─────────────────────────────────────────────
def cleanup(paths):
    """임시 파일 목록 삭제 (오류 무시)"""
    for p in paths:
        try:
            if os.path.exists(p):
                os.remove(p)
        except:
            pass

# ─────────────────────────────────────────────
# 메인 엔드포인트
# ─────────────────────────────────────────────
@app.route("/generate", methods=["POST"])
def generate():
    """
    YouTube Shorts 영상 생성 및 업로드 파이프라인.
    순서: TTS → 음성길이측정 → SRT자막 → Pexels이미지 →
        클립생성 → xfade병합 → 자막합성 → YouTube업로드
    """
    data = request.json
    script = data.get("script", "")
    keyword = data.get("keyword", "뉴스")          # Pexels 검색 키워드
    voice = data.get("voice", "ko-KR-SunHiNeural") # Edge TTS 음성
    title = data.get("title", "")
    description = data.get("description", "")
    tags = data.get("tags", [])

    if not script:
        return json_response({"error": "script is required"}, 400)

    job_id = str(uuid.uuid4())[:8]

    # 파일명: YYYYMMDD_순번_제목.mp4 (날짜별 순번 자동 증가)
    date_str = datetime.now().strftime("%Y%m%d")
    count = len([f for f in os.listdir(WORK_DIR) if f.startswith(date_str) and f.endswith('.mp4')])
    count_str = str(count + 1).zfill(2)
    safe_title = "".join(c for c in title if c.isalnum() or c in (' ', '-', '_')).strip()[:20]
    if not safe_title:
        safe_title = job_id

    audio_path = os.path.join(WORK_DIR, f"{job_id}_audio.mp3")
    video_path = os.path.join(WORK_DIR, f"{date_str}_{count_str}_{safe_title}.mp4")
    srt_path = os.path.join(WORK_DIR, f"{job_id}.srt")
    temp_files = [audio_path, srt_path]  # 최종 정리할 임시 파일 목록

    try:
        # 1. Edge TTS로 한국어 음성 생성
        subprocess.run([
            "edge-tts", "--voice", voice,
            "--text", script,
            "--write-media", audio_path
        ], check=True, timeout=60)

        # 2. ffprobe로 음성 길이 측정 (이미지 구간 분할에 사용)
        result = subprocess.run([
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            audio_path
        ], capture_output=True, text=True)
        duration = float(result.stdout.strip())
        fade_duration = 0.5       # xfade 전환 시간 (초)
        per_image = duration / 3  # 이미지 1장당 표시 시간

        # 3. SRT 자막 파일 생성
        make_srt(script, duration, srt_path)

        # 4. Pexels에서 주제 관련 이미지 3장 다운로드
        image_paths = [os.path.join(WORK_DIR, f"{job_id}_bg{i}.jpg") for i in range(3)]
        for p in image_paths:
            temp_files.append(p)
        download_pexels_images(keyword, image_paths)

        # 5. 이미지 → 클립 변환 (1080x1920 세로 비율, 25fps)
        clip_paths = []
        for i, img_path in enumerate(image_paths):
            clip_path = os.path.join(WORK_DIR, f"{job_id}_clip{i}.mp4")
            temp_files.append(clip_path)
            subprocess.run([
                "ffmpeg", "-y",
                "-loop", "1", "-i", img_path,
                "-t", str(per_image + fade_duration),  # xfade 오버랩 시간 포함
                "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
                "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-r", "25",
                clip_path
            ], check=True, timeout=300)
            clip_paths.append(clip_path)

        # 6. 3개 클립을 xfade(fade) 트랜지션으로 병합
        t1 = per_image - fade_duration           # 1→2 전환 시작 시간
        t2 = per_image * 2 - fade_duration * 2   # 2→3 전환 시작 시간

        merged_video = os.path.join(WORK_DIR, f"{job_id}_merged.mp4")
        temp_files.append(merged_video)

        filter_complex = (
            f"[0:v]setpts=PTS-STARTPTS[v0];"
            f"[1:v]setpts=PTS-STARTPTS[v1];"
            f"[2:v]setpts=PTS-STARTPTS[v2];"
            f"[v0][v1]xfade=transition=fade:duration={fade_duration}:offset={t1}[x1];"
            f"[x1][v2]xfade=transition=fade:duration={fade_duration}:offset={t2}[outv]"
        )

        subprocess.run([
            "ffmpeg", "-y",
            "-i", clip_paths[0],
            "-i", clip_paths[1],
            "-i", clip_paths[2],
            "-filter_complex", filter_complex,
            "-map", "[outv]",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            merged_video
        ], check=True, timeout=180)

        # 7. 병합 영상 + 음성 + 한글 자막 최종 합성
        srt_escaped = srt_path.replace("\\", "/").replace(":", "\\:")  # Windows 경로 이스케이프
        subprocess.run([
            "ffmpeg", "-y",
            "-i", merged_video,
            "-i", audio_path,
            "-vf", f"subtitles='{srt_escaped}':force_style='FontName=Malgun Gothic,FontSize=13,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2,Bold=1,Alignment=2,MarginV=30'",
            "-c:v", "libx264",
            "-c:a", "aac",
            "-pix_fmt", "yuv420p",
            "-shortest",  # 음성 길이 기준으로 영상 종료
            video_path
        ], check=True, timeout=300)

        # 8. YouTube Shorts 업로드
        print(f"[YouTube] 업로드 시작: {title}")
        video_id = upload_to_youtube(video_path, title, description, tags)
        youtube_url = f"https://www.youtube.com/shorts/{video_id}"
        print(f"[YouTube] 업로드 완료: {youtube_url}")

        # 9. 업로드 완료된 파일명에 _uploaded 추가 (로컬 확인용)
        uploaded_path = video_path.replace(".mp4", "_uploaded.mp4")
        os.rename(video_path, uploaded_path)

        # 10. 임시 파일 정리
        cleanup(temp_files)

        return json_response({
            "status": "success",
            "job_id": job_id,
            "video_path": uploaded_path,
            "youtube_url": youtube_url,
            "video_id": video_id
        })

    except subprocess.CalledProcessError as e:
        cleanup(temp_files)
        return json_response({"error": str(e)}, 500)
    except Exception as e:
        cleanup(temp_files)
        return json_response({"error": str(e)}, 500)

# ─────────────────────────────────────────────
# 헬스체크 엔드포인트
# ─────────────────────────────────────────────
@app.route("/health", methods=["GET"])
def health():
    """서버 정상 동작 확인용"""
    return json_response({"status": "ok"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)