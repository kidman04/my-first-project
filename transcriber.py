"""
음성 녹취록 생성 프로그램
- YouTube 링크 또는 영상/음성 파일을 텍스트로 변환합니다.
- 사용법: python transcriber.py
"""

import os
import sys
import whisper
import yt_dlp
from datetime import datetime
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH


def is_youtube_url(text):
    """YouTube URL 여부 확인"""
    return "youtube.com" in text or "youtu.be" in text


def download_youtube_audio(url, output_dir="."):
    """YouTube 영상에서 오디오 추출"""
    print(f"\nYouTube 오디오 다운로드 중...")
    output_path = os.path.join(output_dir, "temp_audio.%(ext)s")

    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": output_path,
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }],
        "quiet": True,
        "no_warnings": True,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        title = info.get("title", "알 수 없는 제목")
        print(f"제목: {title}")

    audio_file = os.path.join(output_dir, "temp_audio.mp3")
    return audio_file, title


def detect_language(model, audio_file):
    """오디오 파일의 언어를 자동 감지"""
    audio = whisper.load_audio(audio_file)
    audio = whisper.pad_or_trim(audio)
    mel = whisper.log_mel_spectrogram(audio).to(model.device)
    _, probs = model.detect_language(mel)
    detected = max(probs, key=probs.get)
    confidence = probs[detected] * 100
    lang_names = {"ko": "한국어", "en": "영어", "ja": "일본어", "zh": "중국어"}
    lang_display = lang_names.get(detected, detected)
    print(f"감지된 언어: {lang_display} (신뢰도 {confidence:.1f}%)")
    return detected


def transcribe_audio(audio_file, model_size="base"):
    """Whisper로 음성 파일을 텍스트로 변환 (언어 자동 감지)"""
    print(f"\nWhisper 모델 로딩 중... (첫 실행 시 다운로드 ~150MB)")
    model = whisper.load_model(model_size)

    print("언어 감지 중...")
    detected_lang = detect_language(model, audio_file)

    print("음성 인식 중... (파일 길이에 따라 수 분 소요될 수 있습니다)")
    result = model.transcribe(audio_file, language=detected_lang, verbose=False)
    result["detected_language"] = detected_lang
    return result


def save_transcript(result, title, output_file):
    """녹취록을 파일로 저장"""
    lang_names = {"ko": "한국어", "en": "영어", "ja": "일본어", "zh": "중국어"}
    lang_display = lang_names.get(result.get("detected_language", ""), "알 수 없음")

    with open(output_file, "w", encoding="utf-8") as f:
        f.write(f"제목: {title}\n")
        f.write(f"생성 일시: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"감지 언어: {lang_display}\n")
        f.write("=" * 60 + "\n\n")

        # 타임스탬프 포함 전체 텍스트
        for segment in result["segments"]:
            start = int(segment["start"])
            minutes, seconds = divmod(start, 60)
            timestamp = f"[{minutes:02d}:{seconds:02d}]"
            f.write(f"{timestamp} {segment['text'].strip()}\n")

        f.write("\n" + "=" * 60 + "\n")
        f.write("[ 전체 텍스트 ]\n\n")
        f.write(result["text"].strip())

    print(f"✅ 텍스트 저장 완료: {os.path.abspath(output_file)}")


def save_transcript_docx(result, title, output_file):
    """녹취록을 Word(.docx) 파일로 저장"""
    lang_names = {"ko": "한국어", "en": "영어", "ja": "일본어", "zh": "중국어"}
    lang_display = lang_names.get(result.get("detected_language", ""), "알 수 없음")

    doc = Document()

    # 제목
    heading = doc.add_heading(title, level=1)
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # 메타 정보
    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = meta.add_run(f"생성 일시: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}  |  감지 언어: {lang_display}")
    run.font.size = Pt(10)
    run.font.color.rgb = RGBColor(0x88, 0x88, 0x88)

    doc.add_paragraph()  # 빈 줄

    # 타임스탬프별 내용
    heading2 = doc.add_heading("녹취록", level=2)
    for segment in result["segments"]:
        start = int(segment["start"])
        minutes, seconds = divmod(start, 60)
        timestamp = f"[{minutes:02d}:{seconds:02d}]"
        p = doc.add_paragraph()
        ts_run = p.add_run(timestamp + " ")
        ts_run.font.bold = True
        ts_run.font.color.rgb = RGBColor(0x00, 0x70, 0xC0)
        p.add_run(segment["text"].strip())

    # 전체 텍스트
    doc.add_paragraph()
    doc.add_heading("전체 텍스트", level=2)
    doc.add_paragraph(result["text"].strip())

    doc.save(output_file)
    print(f"✅ Word 저장 완료:  {os.path.abspath(output_file)}")


def main():
    print("=" * 60)
    print("  음성 녹취록 생성 프로그램")
    print("=" * 60)
    print("YouTube 링크 또는 파일 경로를 입력하세요.")
    print("(예: https://youtube.com/watch?v=... 또는 C:/meeting.mp4)")
    print()

    user_input = input("입력: ").strip()

    if not user_input:
        print("입력값이 없습니다. 프로그램을 종료합니다.")
        sys.exit(1)

    title = ""
    audio_file = ""
    temp_file = False

    try:
        if is_youtube_url(user_input):
            # YouTube 링크 처리
            audio_file, title = download_youtube_audio(user_input)
            temp_file = True
        else:
            # 로컬 파일 처리
            if not os.path.exists(user_input):
                print(f"❌ 파일을 찾을 수 없습니다: {user_input}")
                sys.exit(1)
            audio_file = user_input
            title = os.path.splitext(os.path.basename(user_input))[0]
            print(f"\n파일 확인: {title}")

        # 출력 파일명 생성
        safe_title = "".join(c for c in title if c.isalnum() or c in " _-")[:30].strip()
        now = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = f"녹취록_{safe_title}_{now}.txt"

        # 음성 인식 및 저장
        result = transcribe_audio(audio_file)
        save_transcript(result, title, output_file)
        save_transcript_docx(result, title, output_file.replace(".txt", ".docx"))

    finally:
        # 임시 파일 삭제
        if temp_file and os.path.exists(audio_file):
            os.remove(audio_file)


if __name__ == "__main__":
    main()
