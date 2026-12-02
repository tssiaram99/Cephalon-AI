import os
import random
import select
import subprocess
import sys
import threading
from selectors import DefaultSelector, EVENT_READ
import evdev
from evdev import ecodes
import numpy as np
from openwakeword.model import Model
import fcntl
import json

def set_hud(state, msg=""):
    try:
        with open("/tmp/cephalon_state.json", "w") as f:
            json.dump({"state": state, "msg": msg}, f)
    except OSError:
        pass

lock_file = open("/tmp/cephalon_atlas.lock", "w")
try:
    fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    print("⚠️ Cephalon/Atlas is already running (run 'atlas-stop' or 'atlas-logs' to view it).")
    sys.exit(0)

WAKE_WORD = os.path.expanduser("~/CephalonAI/wakeword/Hey_Atlas.onnx")  # Match your exact .onnx filename
WAKE_WORD_NAME = os.path.splitext(os.path.basename(WAKE_WORD))[0]
THRESHOLD = 0.5
PTT_KEY = ecodes.KEY_RIGHTCTRL  # Match your detected PTT key
PIPER_MODEL = os.path.expanduser("~/.local/share/piper-voices/vasco.onnx")

STARTUP_GREETINGS = [
    "Cephalon online. Audio sensors calibrated and awaiting your command.",
    "Systems initialized. How may I assist you, Operator?",
    "Core active. All subroutines nominal and listening.",
    "Cephalon interface ready. Standing by for input.",
    "Link established. What is our objective today?"
]

WAKE_RESPONSES = [
    "Yes, Operator?",
    "Listening.",
    "At your service.",
    "Online. Go ahead.",
    "Awaiting input."
]

def speak(text):
    stop_anim = threading.Event()
    frames = [
        "▁▂▃▅▇▅▃▂▁  [CEPHALON SPEAKING]",
        "▂▃▅▇▅▃▂▁▂  [CEPHALON SPEAKING]",
        "▃▅▇▅▃▂▁▂▃  [CEPHALON SPEAKING]",
        "▅▇▅▃▂▁▂▃▅  [CEPHALON SPEAKING]",
        "▇▅▃▂▁▂▃▅▇  [CEPHALON SPEAKING]",
        "▅▃▂▁▂▃▅▇▅  [CEPHALON SPEAKING]",
        "▃▂▁▂▃▅▇▅▃  [CEPHALON SPEAKING]",
        "▂▁▂▃▅▇▅▃▂  [CEPHALON SPEAKING]",
    ]

    def animate():
        sys.stdout.write("\033[?25l")  # Hide cursor
        sys.stdout.flush()
        idx = 0
        while not stop_anim.is_set():
            frame = frames[idx % len(frames)]
            sys.stdout.write(f"\r\033[33m{frame}\033[0m")
            sys.stdout.flush()
            idx += 1
            stop_anim.wait(0.08)
        sys.stdout.write("\r\033[K\033[?25h")  # Clear line & restore cursor
        sys.stdout.flush()

    anim_thread = threading.Thread(target=animate, daemon=True)
    anim_thread.start()

    try:
        piper = subprocess.Popen(
            ["piper", "--model", PIPER_MODEL, "--length_scale", "0.85", "--output-raw"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
        )
        pw_play = subprocess.Popen(
            ["pw-play", "--raw", "--rate", "22050", "--channels", "1", "--format", "s16", "-"],
            stdin=piper.stdout, stderr=subprocess.DEVNULL
        )
        piper.stdout.close()
        piper.communicate(input=text.encode("utf-8"))
        pw_play.wait()
    finally:
        stop_anim.set()
        anim_thread.join()


# Set up non-blocking evdev selector for instant PTT bypass
ptt_sel = DefaultSelector()
for path in evdev.list_devices():
    dev = evdev.InputDevice(path)
    if PTT_KEY in dev.capabilities().get(ecodes.EV_KEY, []):
        ptt_sel.register(dev, EVENT_READ)

def ptt_pressed():
    for key, _ in ptt_sel.select(timeout=0):
        for event in key.fileobj.read():
            if event.type == ecodes.EV_KEY and event.code == PTT_KEY and event.value == 1:
                return True
    return False

print("⏳ Loading 'Cephalon' model...")
oww = Model(wakeword_models=[WAKE_WORD], inference_framework="onnx")

greeting = random.choice(STARTUP_GREETINGS)
print(f"🤖 {greeting}")
speak(greeting)

import time

cmd = ["parecord", "--raw", "--rate=16000", "--channels=1", "--format=s16le"]

def start_mic():
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
    try:
        proc.wait(timeout=0.35)
        return None
    except subprocess.TimeoutExpired:
        return proc

def stop_mic(proc):
    if proc and proc.poll() is None:
        proc.terminate()
        proc.wait()

mic = start_mic()
if mic:
    print(f"👂 Listening for '{WAKE_WORD_NAME}', hold [Right Ctrl], or type below...")
else:
    print("⚠️ No microphone detected — running in typed-prompt mode (auto-checking mic)...")

last_mic_check = time.time()

try:
    while True:
        score = 0.0

        # Periodically check if a mic was plugged back in (every 3 seconds)
        if mic is None and (time.time() - last_mic_check) >= 3.0:
            last_mic_check = time.time()
            mic = start_mic()
            if mic:
                print(f"\n🎙️ Microphone detected! Listening for '{WAKE_WORD_NAME}' or hold [Right Ctrl]...")

        if mic:
            raw = bytearray()
            while len(raw) < 2560:
                chunk = mic.stdout.read(2560 - len(raw))
                if not chunk:
                    break
                raw.extend(chunk)

            if len(raw) < 2560:
                print("\n⚠️ Microphone disconnected — switching to typed-prompt mode...")
                stop_mic(mic)
                mic = None
            else:
                audio = np.frombuffer(raw, dtype=np.int16)
                score = oww.predict(audio)[WAKE_WORD_NAME]
                vol = int(np.abs(audio).mean())
                bar = "█" * int(score * 20)
                print(f"\rMic Vol: {vol:<4} | Confidence: {score:.2f} | {bar:<20}", end="", flush=True)
        else:
            select.select([sys.stdin], [], [], 0.1)

        # Path C: Typed Prompt in Terminal (only active when launched in an interactive terminal)
        if sys.stdin.isatty():
            rlist, _, _ = select.select([sys.stdin], [], [], 0.0)
            if rlist:
                typed_text = sys.stdin.readline().strip()
                if typed_text:
                    print("\n⌨️ Typed prompt received...")
                    stop_mic(mic)
                    safe_text = typed_text.replace('"', '\\"')
                    res = subprocess.run(
                        ["bash", "-c", f'source ~/.bashrc && cephalonvc --text "{safe_text}"'],
                        env={**os.environ, "NO_FASTFETCH": "1"}
                    )
                    if res.returncode == 99:
                        print("\n🛑 Voice shutdown command received. Exiting...")
                        stop_mic(mic)
                        sys.exit(99)
                    oww.reset()
                    mic = start_mic()
                    print(f"\n👂 Ready for '{WAKE_WORD_NAME}', [Right Ctrl], or typed prompt...")

        # Path A: Instant Hold-to-Speak
        if mic and ptt_pressed():
            print("\n\n🎙️ PTT held! Recording immediately...")
            stop_mic(mic)
            res = subprocess.run(
                ["bash", "-c", "source ~/.bashrc && cephalonvc"],
                env={**os.environ, "NO_FASTFETCH": "1"}
            )
            if res.returncode == 99:
                print("\n🛑 Voice shutdown command received. Exiting...")
                break
            oww.reset()
            mic = start_mic()
            print(f"\n👂 Listening for '{WAKE_WORD_NAME}', hold [Right Ctrl], or type below...")

        # Path B: Hands-free Wake Word
        elif mic and score >= THRESHOLD:
            print(f"\n\n✨ '{WAKE_WORD_NAME}' detected! Launching hands-free voicechat...")
            ack = random.choice(WAKE_RESPONSES)
            print(f"🤖 {ack}")
            speak(ack)
            res = subprocess.run(
                ["bash", "-c", "source ~/.bashrc && cephalonvc cephalon --auto"],
                env={**os.environ, "NO_FASTFETCH": "1"}
            )
            if res.returncode == 99:
                print("\n🛑 Voice shutdown command received. Exiting...")
                exit_code = 99
                break
            oww.reset()
            mic = start_mic()
            print(f"\n👂 Listening for '{WAKE_WORD_NAME}', hold [Right Ctrl], or type below...")

except KeyboardInterrupt:
    print("\n\n🛑 Stopping listener.")
finally:
    stop_mic(mic)
