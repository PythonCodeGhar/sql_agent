"""Local CLI: choose DB, input mode (text/voice) and guardrail level.

python cli.py                                   # interactive menu
python cli.py --db college.db --mode voice --guardrail strict
"""
import argparse
import os
import shutil

from core import GUARDRAILS, ask, is_exit

RATE = 16000


def pick(title, options, default):
    print(f"\n{title}")
    for i, o in enumerate(options, 1):
        print(f"  {i}. {o}" + ("  (default)" if o == default else ""))
    raw = input("Choose number: ").strip()
    return options[int(raw) - 1] if raw.isdigit() and 1 <= int(raw) <= len(options) else default


def upload_db(path: str) -> str:
    """'Upload' locally = copy the chosen .db into ./data."""
    path = path.strip().strip('"')
    if not os.path.isfile(path):
        raise SystemExit(f"File not found: {path}")
    os.makedirs("data", exist_ok=True)
    dest = os.path.join("data", os.path.basename(path))
    if os.path.abspath(path) != os.path.abspath(dest):
        shutil.copy(path, dest)
    return dest


def listen(seconds: int) -> str | None:
    import sounddevice as sd
    import speech_recognition as sr

    print("Listening...")
    data = sd.rec(seconds * RATE, samplerate=RATE, channels=1, dtype="int16")
    sd.wait()
    try:
        return sr.Recognizer().recognize_google(sr.AudioData(data.tobytes(), RATE, 2), language="en-IN")
    except sr.UnknownValueError:
        print("Please speak clearly.")
    except sr.RequestError as e:
        print(f"Speech service error: {e}")
    return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--db")
    p.add_argument("--mode", choices=["text", "voice"])
    p.add_argument("--guardrail", choices=GUARDRAILS)
    p.add_argument("--seconds", type=int, default=6)
    a = p.parse_args()

    db = a.db or input("Path to SQLite .db file [college.db]: ").strip() or "college.db"
    db = upload_db(db)
    mode = a.mode or pick("Input mode", ["text", "voice"], "text")
    guard = a.guardrail or pick("Guardrail level", list(GUARDRAILS), "basic")
    print(f"\nDB={db} | mode={mode} | guardrail={guard} | say/type 'exit' to quit")

    while True:
        text = input("You: ").strip() if mode == "text" else listen(a.seconds)
        if not text:
            continue
        if mode == "voice":
            print(f"You said: {text}")
        if is_exit(text):
            print("exit")
            break
        try:
            print(ask(text, db, guard))
        except Exception as e:  # keep the loop alive on LLM/SQL errors
            print(f"Error: {e}")


if __name__ == "__main__":
    main()
