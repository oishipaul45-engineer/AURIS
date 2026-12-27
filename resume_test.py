import sounddevice as sd
import time, random, webrtcvad
from array import array
from itertools import cycle

mic, out = 1, 4

assert "PRIME 141" in sd.query_devices(out, "output")["name"], "Earbuds number changed"
assert "Microphone Array" in sd.query_devices(mic, "input")["name"], "Mic number changed"

rate = int(sd.query_devices(out)["default_samplerate"])
n = rate // 50

noise = cycle([
    array("h", (random.randint(-800,800)
    for _ in range(n))).tobytes()
    for _ in range(50)
])

def play(buf, frames, timing, status):
    buf[:] = next(noise)

from statistics import median
vad = webrtcvad.Vad(2)

def read_level():
    raw = bytes(src.read(320)[0])
    samples = array("h", raw)
    rms = (sum(x*x for x in samples)/320)**0.5
    return rms, vad.is_speech(raw, 16000)

try:
    with sd.RawInputStream(
        device=mic, samplerate=16000,
        channels=1, dtype="int16", blocksize=320
    ) as src, sd.RawOutputStream(
        device=out, samplerate=rate,
        channels=1, dtype="int16",
        blocksize=n, callback=play
    ) as speaker:

        print("Stay quiet for 3 seconds...")

        gate = max(30, median(
            read_level()[0] for _ in range(150)
        ) * 2)

        print("AURIS READY")
        print("Noise threshold:", round(gate))
        print("Say hello once.")

        deadline = 0
        quiet = 5

        while True:
            frames = [read_level() for _ in range(5)]
            hits = sum(v and rms > gate for rms, v in frames)
            now = time.monotonic()

            if deadline:
                if now >= deadline:
                    print("\nRestarting audio...", flush=True)
                    speaker.start()
                    print("PLAYING | Output active:", speaker.active)
                    deadline = 0
                    quiet = 0

            elif hits < 2:
                quiet += 1

            elif hits >= 3 and quiet >= 5:
                speaker.abort()
                deadline = time.monotonic() + 4

            else:
                quiet = 0

            status = f"PAUSED {max(0,deadline-now):.1f}s" if deadline else "PLAYING"

            print(
                f"\r{status:15} | Voice {hits}/5 | Mic {max(x[0] for x in frames):5.0f}",
                end="",
                flush=True
            )

except KeyboardInterrupt:
    print("\nAURIS stopped")
