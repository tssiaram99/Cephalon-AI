import subprocess
import sys
import wave
import numpy as np
from selectors import DefaultSelector, EVENT_READ
import evdev
from evdev import ecodes

TARGET_KEY = ecodes.KEY_RIGHTCTRL  # Match your PTT key
OUT_WAV = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else "/tmp/voicechat_in.wav"
START_NOW = "--now" in sys.argv
AUTO_MODE = "--auto" in sys.argv

# Mode 1: Hands-Free Auto-Stop on Silence (using pw-record + peak volume debug)
if AUTO_MODE:
    SILENCE_SECONDS = 1.4
    MAX_SECONDS = 15

    print("🎙️ Listening hands-free (speak now)...", flush=True)
    rec = subprocess.Popen(
        ["pw-record", "--raw", "--rate", "16000", "--channels", "1", "--format", "s16", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0
    )

    frames = []
    ambient_vols = []
    spoke = False
    silent_chunks = 0
    peak_vol = 0
    chunks_per_sec = 10
    max_silent_chunks = int(SILENCE_SECONDS * chunks_per_sec)
    max_total_chunks = int(MAX_SECONDS * chunks_per_sec)
    threshold = 120

    try:
        for i in range(max_total_chunks):
            raw = bytearray()
            while len(raw) < 3200:  # 0.1s chunk
                chunk = rec.stdout.read(3200 - len(raw))
                if not chunk:
                    break
                raw.extend(chunk)
            if len(raw) < 3200:
                break

            frames.append(bytes(raw))
            vol = int(np.abs(np.frombuffer(raw, dtype=np.int16)).mean())
            if vol > peak_vol:
                peak_vol = vol

             # First 0.4s: measure ambient room noise floor
            if i < 4:
                ambient_vols.append(vol)
                if i == 3:
                    noise_floor = int(np.mean(ambient_vols))
                    threshold = max(65, int(noise_floor * 1.25) + 5)
                    print(f"📊 Noise floor: {noise_floor} | Speech threshold: {threshold}", flush=True)
                continue

            if vol >= threshold:
                if not spoke:
                    print(f"🗣️ Speech started (vol: {vol})", flush=True)
                spoke = True
                silent_chunks = 0
            elif spoke:
                silent_chunks += 1
                if silent_chunks >= max_silent_chunks:
                    print(f"🤫 Silence detected (vol: {vol}) — stopping.", flush=True)
                    break
    finally:
        rec.terminate()
        rec.wait()

    if not spoke:
        print(f"❌ No speech detected (peak vol: {peak_vol}, threshold: {threshold}).", flush=True)
        sys.exit(1)

    with wave.open(OUT_WAV, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"".join(frames))

    print("⏹️ Sent!", flush=True)
    sys.exit(0)


# Mode 2 & 3: Push-to-Talk (Hold Right Ctrl)
devices = [evdev.InputDevice(path) for path in evdev.list_devices()]
keyboards = [d for d in devices if TARGET_KEY in d.capabilities().get(ecodes.EV_KEY, [])]

if not keyboards:
    print("❌ No keyboard device found.")
    sys.exit(1)

rec_proc = None
if START_NOW:
    print("🔴 Recording (hold key)...")
    rec_proc = subprocess.Popen(
        ["pw-record", "--rate", "16000", "--channels", "1", "--format", "s16", OUT_WAV],
        stderr=subprocess.DEVNULL
    )
else:
    print("🎙️ Hold [Right Ctrl] to speak, release to send...")

sel = DefaultSelector()
for kb in keyboards:
    sel.register(kb, EVENT_READ)

try:
    while True:
        for key, _ in sel.select():
            for event in key.fileobj.read():
                if event.type == ecodes.EV_KEY and event.code == TARGET_KEY:
                    if event.value == 1 and rec_proc is None:
                        print("🔴 Recording...")
                        rec_proc = subprocess.Popen(
                            ["pw-record", "--rate", "16000", "--channels", "1", "--format", "s16", OUT_WAV],
                            stderr=subprocess.DEVNULL
                        )
                    elif event.value == 0 and rec_proc is not None:
                        rec_proc.terminate()
                        rec_proc.wait()
                        print("⏹️ Sent!")
                        sys.exit(0)
finally:
    if rec_proc and rec_proc.poll() is None:
        rec_proc.terminate()
