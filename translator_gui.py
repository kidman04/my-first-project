"""
실시간 컨퍼런스콜 번역기 (GUI 버전)
"""

import tkinter as tk
from tkinter import scrolledtext, font
import pyaudiowpatch as pyaudio
import speech_recognition as sr
import wave
import tempfile
import os
import threading
from datetime import datetime
from deep_translator import GoogleTranslator


CHUNK = 1024
RECORD_SECONDS = 5


class TranslatorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("실시간 컨퍼런스콜 번역기")
        self.root.geometry("800x680")
        self.root.minsize(700, 500)
        self.root.configure(bg="#1e1e2e")
        self.root.resizable(True, True)

        self.is_running = False
        self.stream = None
        self.p = None
        self.output_file = None

        self._build_ui()

    def _build_ui(self):
        # 상단 타이틀
        title_frame = tk.Frame(self.root, bg="#1e1e2e")
        title_frame.pack(fill="x", padx=20, pady=(15, 5))

        tk.Label(
            title_frame,
            text="🎙️  실시간 컨퍼런스콜 번역기",
            font=("맑은 고딕", 16, "bold"),
            bg="#1e1e2e", fg="#cdd6f4"
        ).pack(side="left")

        # 상태 표시
        self.status_label = tk.Label(
            title_frame,
            text="● 대기 중",
            font=("맑은 고딕", 11),
            bg="#1e1e2e", fg="#6c7086"
        )
        self.status_label.pack(side="right")

        # 구분선
        tk.Frame(self.root, bg="#313244", height=1).pack(fill="x", padx=20)

        # 번역 결과 출력 창
        text_frame = tk.Frame(self.root, bg="#1e1e2e")
        text_frame.pack(fill="both", expand=True, padx=20, pady=10)

        self.text_area = scrolledtext.ScrolledText(
            text_frame,
            wrap=tk.WORD,
            font=("맑은 고딕", 11),
            bg="#181825", fg="#cdd6f4",
            insertbackground="#cdd6f4",
            selectbackground="#45475a",
            relief="flat",
            padx=12, pady=12,
            state="disabled"
        )
        self.text_area.pack(fill="both", expand=True)

        # 텍스트 색상 태그
        self.text_area.tag_config("time",     foreground="#6c7086", font=("맑은 고딕", 9))
        self.text_area.tag_config("original", foreground="#89b4fa", font=("맑은 고딕", 11, "bold"))
        self.text_area.tag_config("korean",   foreground="#a6e3a1", font=("맑은 고딕", 11))
        self.text_area.tag_config("english",  foreground="#fab387", font=("맑은 고딕", 11))
        self.text_area.tag_config("divider",  foreground="#313244")
        self.text_area.tag_config("info",     foreground="#f9e2af", font=("맑은 고딕", 10))

        # 하단 버튼 영역
        btn_frame = tk.Frame(self.root, bg="#1e1e2e")
        btn_frame.pack(fill="x", padx=20, pady=(0, 15))

        self.start_btn = tk.Button(
            btn_frame,
            text="▶  번역 시작",
            font=("맑은 고딕", 12, "bold"),
            bg="#89b4fa", fg="#1e1e2e",
            activebackground="#74c7ec", activeforeground="#1e1e2e",
            relief="flat", padx=20, pady=8,
            cursor="hand2",
            command=self.start_translation
        )
        self.start_btn.pack(side="left")

        self.stop_btn = tk.Button(
            btn_frame,
            text="■  번역 중지",
            font=("맑은 고딕", 12, "bold"),
            bg="#f38ba8", fg="#1e1e2e",
            activebackground="#eba0ac", activeforeground="#1e1e2e",
            relief="flat", padx=20, pady=8,
            cursor="hand2",
            state="disabled",
            command=self.stop_translation
        )
        self.stop_btn.pack(side="left", padx=(10, 0))

        self.clear_btn = tk.Button(
            btn_frame,
            text="🗑  지우기",
            font=("맑은 고딕", 12),
            bg="#45475a", fg="#cdd6f4",
            activebackground="#585b70", activeforeground="#cdd6f4",
            relief="flat", padx=20, pady=8,
            cursor="hand2",
            command=self.clear_text
        )
        self.clear_btn.pack(side="left", padx=(10, 0))

        self.open_btn = tk.Button(
            btn_frame,
            text="📂  저장 파일 열기",
            font=("맑은 고딕", 12),
            bg="#45475a", fg="#cdd6f4",
            activebackground="#585b70", activeforeground="#cdd6f4",
            relief="flat", padx=20, pady=8,
            cursor="hand2",
            command=self.open_output_file
        )
        self.open_btn.pack(side="right")

        self.save_label = tk.Label(
            btn_frame,
            text="",
            font=("맑은 고딕", 9),
            bg="#1e1e2e", fg="#6c7086"
        )
        self.save_label.pack(side="right", padx=(0, 10))

    def log(self, text, tag=None):
        """텍스트 출력창에 메시지 추가"""
        self.text_area.config(state="normal")
        if tag:
            self.text_area.insert("end", text, tag)
        else:
            self.text_area.insert("end", text)
        self.text_area.see("end")
        self.text_area.config(state="disabled")

    def open_output_file(self):
        """저장된 번역 파일 열기"""
        if self.output_file and os.path.exists(self.output_file):
            os.startfile(self.output_file)
        else:
            self.log("아직 저장된 파일이 없습니다. 번역을 시작하세요.\n", "info")

    def clear_text(self):
        self.text_area.config(state="normal")
        self.text_area.delete("1.0", "end")
        self.text_area.config(state="disabled")

    def start_translation(self):
        self.is_running = True
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.status_label.config(text="● 번역 중", fg="#a6e3a1")

        self.output_file = f"번역록_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        self.save_label.config(text=f"저장: {self.output_file}")

        with open(self.output_file, "w", encoding="utf-8") as f:
            f.write(f"번역 시작: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write("=" * 60 + "\n")

        self.log("컨퍼런스콜을 재생하세요. 번역이 자동으로 시작됩니다.\n\n", "info")

        threading.Thread(target=self._capture_loop, daemon=True).start()

    def stop_translation(self):
        self.is_running = False
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.status_label.config(text="● 대기 중", fg="#6c7086")
        self.log("\n번역이 중지되었습니다.\n", "info")

    def _capture_loop(self):
        self.p = pyaudio.PyAudio()
        try:
            device = self.p.get_default_wasapi_loopback()
            if not device:
                self.log("❌ 시스템 오디오 장치를 찾을 수 없습니다.\n", "info")
                return

            sample_rate = int(device["defaultSampleRate"])
            channels = min(device["maxInputChannels"], 2)

            stream = self.p.open(
                format=pyaudio.paInt16,
                channels=channels,
                rate=sample_rate,
                input=True,
                input_device_index=device["index"],
                frames_per_buffer=CHUNK,
            )

            while self.is_running:
                frames = []
                for _ in range(int(sample_rate / CHUNK * RECORD_SECONDS)):
                    if not self.is_running:
                        break
                    data = stream.read(CHUNK, exception_on_overflow=False)
                    frames.append(data)

                if frames:
                    audio_data = b"".join(frames)
                    threading.Thread(
                        target=self._process_audio,
                        args=(audio_data, sample_rate, channels),
                        daemon=True
                    ).start()

            stream.stop_stream()
            stream.close()

        except Exception as e:
            self.log(f"❌ 오류: {e}\n", "info")
        finally:
            if self.p:
                self.p.terminate()

    def _process_audio(self, audio_data, sample_rate, channels):
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name

        try:
            with wave.open(tmp_path, 'wb') as wf:
                p_temp = pyaudio.PyAudio()
                wf.setnchannels(channels)
                wf.setsampwidth(p_temp.get_sample_size(pyaudio.paInt16))
                wf.setframerate(sample_rate)
                wf.writeframes(audio_data)
                p_temp.terminate()

            recognizer = sr.Recognizer()
            original = None

            for lang in ["ko-KR", "en-US"]:
                try:
                    with sr.AudioFile(tmp_path) as source:
                        audio = recognizer.record(source)
                    original = recognizer.recognize_google(audio, language=lang)
                    break
                except sr.UnknownValueError:
                    continue
                except Exception:
                    return

            if not original or not original.strip():
                return

            ko_text = GoogleTranslator(source="auto", target="ko").translate(original)
            en_text = GoogleTranslator(source="auto", target="en").translate(original)
            timestamp = datetime.now().strftime("%H:%M:%S")

            # GUI 업데이트 (메인 스레드에서)
            self.root.after(0, self._display_result, timestamp, original, ko_text, en_text)

            # 파일 저장
            if self.output_file:
                with open(self.output_file, "a", encoding="utf-8") as f:
                    f.write(f"\n[{timestamp}]\n")
                    f.write(f"  원문   : {original}\n")
                    f.write(f"  한국어 : {ko_text}\n")
                    f.write(f"  English: {en_text}\n")
                    f.write("-" * 60 + "\n")

        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

    def _display_result(self, timestamp, original, ko_text, en_text):
        self.log(f"[{timestamp}]\n", "time")
        self.log(f"  원문    : {original}\n", "original")
        self.log(f"  한국어  : {ko_text}\n", "korean")
        self.log(f"  English : {en_text}\n", "english")
        self.log("─" * 55 + "\n", "divider")


if __name__ == "__main__":
    root = tk.Tk()
    app = TranslatorApp(root)
    root.mainloop()
