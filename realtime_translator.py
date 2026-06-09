"""
실시간 컨퍼런스콜 번역기
- 컴퓨터에서 재생되는 오디오를 실시간으로 캡처
- 음성을 텍스트로 변환 후 한국어 ↔ 영어 번역
- 화면 출력 + 파일 저장
"""

import pyaudiowpatch as pyaudio
import speech_recognition as sr
import wave
import tempfile
import os
import threading
from datetime import datetime
from deep_translator import GoogleTranslator


# 설정
CHUNK = 1024
RECORD_SECONDS = 5      # 몇 초 단위로 인식할지
OUTPUT_FILE = f"번역록_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"


def get_loopback_device(p):
    """시스템 오디오(루프백) 장치 찾기"""
    default_speakers = p.get_default_wasapi_loopback()
    if default_speakers:
        print(f"오디오 장치: {default_speakers['name']}")
        return default_speakers
    raise Exception("시스템 오디오 장치를 찾을 수 없습니다.")


def detect_and_translate(text, target_lang):
    """텍스트 언어 감지 후 번역"""
    try:
        translated = GoogleTranslator(source="auto", target=target_lang).translate(text)
        return translated
    except Exception as e:
        return f"[번역 오류: {e}]"


def process_audio(audio_data, sample_rate, channels, output_file):
    """오디오 데이터를 텍스트로 변환 후 번역"""
    # 임시 WAV 파일 저장
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_path = tmp.name

    with wave.open(tmp_path, 'wb') as wf:
        p_temp = pyaudio.PyAudio()
        wf.setnchannels(channels)
        wf.setsampwidth(p_temp.get_sample_size(pyaudio.paInt16))
        wf.setframerate(sample_rate)
        wf.writeframes(audio_data)
        p_temp.terminate()

    # 음성 인식
    recognizer = sr.Recognizer()
    try:
        with sr.AudioFile(tmp_path) as source:
            audio = recognizer.record(source)
        original = recognizer.recognize_google(audio, language="ko-KR")
    except sr.UnknownValueError:
        # 한국어 인식 실패 시 영어로 재시도
        try:
            with sr.AudioFile(tmp_path) as source:
                audio = recognizer.record(source)
            original = recognizer.recognize_google(audio, language="en-US")
        except sr.UnknownValueError:
            os.remove(tmp_path)
            return
    except Exception:
        os.remove(tmp_path)
        return
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    if not original.strip():
        return

    # 번역 (한국어→영어, 영어→한국어 동시 출력)
    ko_text = detect_and_translate(original, "ko")
    en_text = detect_and_translate(original, "en")

    timestamp = datetime.now().strftime("%H:%M:%S")

    # 출력
    print(f"\n[{timestamp}]")
    print(f"  원문    : {original}")
    print(f"  한국어  : {ko_text}")
    print(f"  English : {en_text}")
    print("-" * 60)

    # 파일 저장
    with open(output_file, "a", encoding="utf-8") as f:
        f.write(f"\n[{timestamp}]\n")
        f.write(f"  원문    : {original}\n")
        f.write(f"  한국어  : {ko_text}\n")
        f.write(f"  English : {en_text}\n")
        f.write("-" * 60 + "\n")


def main():
    print("=" * 60)
    print("  실시간 컨퍼런스콜 번역기")
    print("=" * 60)
    print("컴퓨터에서 재생되는 오디오를 실시간으로 번역합니다.")
    print("종료하려면 Ctrl+C 를 누르세요.")
    print(f"번역 결과 저장: {OUTPUT_FILE}")
    print("=" * 60)

    p = pyaudio.PyAudio()

    try:
        device = get_loopback_device(p)
    except Exception as e:
        print(f"❌ 오류: {e}")
        p.terminate()
        return

    sample_rate = int(device["defaultSampleRate"])
    channels = min(device["maxInputChannels"], 2)

    stream = p.open(
        format=pyaudio.paInt16,
        channels=channels,
        rate=sample_rate,
        input=True,
        input_device_index=device["index"],
        frames_per_buffer=CHUNK,
    )

    # 파일 초기화
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(f"번역 시작: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write("=" * 60 + "\n")

    print("\n🎙️  실시간 번역 시작! 컨퍼런스콜을 재생하세요.\n")

    try:
        while True:
            frames = []
            for _ in range(0, int(sample_rate / CHUNK * RECORD_SECONDS)):
                data = stream.read(CHUNK, exception_on_overflow=False)
                frames.append(data)

            audio_data = b"".join(frames)

            # 별도 스레드에서 처리 (다음 녹음과 병렬 처리)
            t = threading.Thread(
                target=process_audio,
                args=(audio_data, sample_rate, channels, OUTPUT_FILE)
            )
            t.daemon = True
            t.start()

    except KeyboardInterrupt:
        print("\n\n번역을 종료합니다.")
        print(f"저장 파일: {os.path.abspath(OUTPUT_FILE)}")
    finally:
        stream.stop_stream()
        stream.close()
        p.terminate()


if __name__ == "__main__":
    main()
