import sys
import wave
import subprocess
import numpy as np

OUT_WAV = sys.argv.pop()
SILENCE_THRESHOLD = 1500   # Lowered so normal speech triggers reliably
SILENCE_DURATION = 1.5    # Seconds of silence after speech before stopping
MAX_RECORD_SECONDS = 30   # Safety cutoff

SAMPLE_RATE = 16000
CHUNK_SAMPLES = 1600      # 0.1s per chunk
CHUNK_BYTES = CHUNK_SAMPLES * 2

cmd = ["parecord", "--raw", "--rate=16000", "--channels=1", "--format=s16le"]
mic = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)

frames = []
started_speaking = False
silent_chunks = 0
max_silent_chunks = int(SILENCE_DURATION / 0.1)
max_total_chunks = int(MAX_RECORD_SECONDS / 0.1)

try:
    for _ in range(max_total_chunks):
        raw = bytearray()
        while len(raw) < CHUNK_BYTES:
            part = mic.stdout.read(CHUNK_BYTES - len(raw))
            if not part:
                break
            raw.extend(part)
        if len(raw) < CHUNK_BYTES:
            break

        audio = np.frombuffer(raw, dtype=np.int16)
        vol = int(np.abs(audio).mean())

        if vol >= SILENCE_THRESHOLD:
            started_speaking = True
            silent_chunks = 0
            frames.append(bytes(raw))
            print(f"\r🎙️ Speaking... (Vol: {vol:<4})   ", end="", flush=True)
        else:
            if started_speaking:
                frames.append(bytes(raw))
                silent_chunks += 1
                print(f"\r⏳ Silence... ({silent_chunks * 0.1:.1f}s)   ", end="", flush=True)
                if silent_chunks >= max_silent_chunks:
                    break
            else:
                frames.append(bytes(raw))
                if len(frames) > 3:
                    frames.pop(0)
                print(f"\r👂 Waiting for speech... (Vol: {vol:<4})", end="", flush=True)
finally:
    mic.terminate()
    mic.wait()
    print()

if started_speaking and frames:
    with wave.open(OUT_WAV, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(b"".join(frames))
