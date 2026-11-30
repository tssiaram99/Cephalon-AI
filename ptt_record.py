import subprocess
import sys
from selectors import DefaultSelector, EVENT_READ
import evdev
from evdev import ecodes

TARGET_KEY = ecodes.KEY_RIGHTCTRL  # Match your detected PTT key
OUT_WAV = sys.argv[1] if len(sys.argv) > 1 else "/tmp/voicechat_in.wav"
START_NOW = "--now" in sys.argv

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
