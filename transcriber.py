"""
실시간 음성 녹취 프로그램
마이크로 말하면 텍스트로 변환해서 파일로 저장합니다.
"""

import speech_recognition as sr
from datetime import datetime
import os


def get_output_filename():
    """녹취록 파일명을 날짜/시간 기반으로 생성"""
    now = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"녹취록_{now}.txt"


def transcribe(output_file):
    """마이크 입력을 텍스트로 변환하여 파일에 저장"""
    recognizer = sr.Recognizer()
    mic = sr.Microphone()

    print("=" * 50)
    print("  실시간 음성 녹취 프로그램")
    print("=" * 50)
    print(f"저장 파일: {output_file}")
    print("말씀하시면 자동으로 텍스트로 변환됩니다.")
    print("종료하려면 Ctrl+C 를 누르세요.")
    print("=" * 50)

    # 주변 소음에 맞게 마이크 감도 조정
    print("\n마이크 감도 조정 중... 잠시 기다려 주세요.")
    with mic as source:
        recognizer.adjust_for_ambient_noise(source, duration=2)
    print("준비 완료! 말씀하세요.\n")

    with open(output_file, "w", encoding="utf-8") as f:
        f.write(f"녹취 시작: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write("=" * 50 + "\n\n")

        while True:
            try:
                with mic as source:
                    print("듣는 중...", end=" ", flush=True)
                    audio = recognizer.listen(source, timeout=5, phrase_time_limit=30)

                print("변환 중...", end=" ", flush=True)
                text = recognizer.recognize_google(audio, language="ko-KR")

                timestamp = datetime.now().strftime("%H:%M:%S")
                line = f"[{timestamp}] {text}"

                print(f"\n✅ {line}")
                f.write(line + "\n")
                f.flush()  # 바로 파일에 저장

            except sr.WaitTimeoutError:
                print("(소리 없음)")
            except sr.UnknownValueError:
                print("(인식 불가)")
            except sr.RequestError as e:
                print(f"\n⚠️  인터넷 연결을 확인하세요: {e}")
            except KeyboardInterrupt:
                print("\n\n녹취를 종료합니다.")
                f.write(f"\n\n녹취 종료: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                break

    print(f"\n녹취록이 저장되었습니다: {os.path.abspath(output_file)}")


if __name__ == "__main__":
    output_file = get_output_filename()
    transcribe(output_file)
