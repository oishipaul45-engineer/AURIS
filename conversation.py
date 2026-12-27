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

        paused = False
        voice = silence = 0

        while True:
            frames = [read_level() for _ in range(5)]

            hits = sum(
                v and rms > gate for rms, v in frames
            )

            voice = voice + 1 if hits >= 3 else 0
            silence = silence + 1 if hits < 2 else 0

            if not paused and voice >= 2:
                speaker.abort()
                paused = True
                print("\nSpeech detected - paused")

            elif paused and silence >= 20:
                speaker.start()
                paused = False
                print("\nResumed after 2 seconds of quiet")

            state = "PAUSED" if paused else "PLAYING"

            print(
                f"\r{state:8} | Voice {hits}/5 | Quiet {min(silence,20)/10:.1f}s",
                end="",
                flush=True
            )

except KeyboardInterrupt:
    print("\nAURIS stopped")
