import sounddevice as sd
import webrtcvad, random, time
from array import array
from itertools import cycle

for i, d in enumerate(sd.query_devices()):
    if sd.query_hostapis(d["hostapi"])["name"] == "MME":
        kind = "MIC" if d["max_input_channels"] else "OUT"
        print(i, kind, d["name"])

mic = int(input("Laptop MIC number: "))
out = int(input("Earbuds OUT number: "))

rate = int(sd.query_devices(out)["default_samplerate"])
n = rate // 50

noise = cycle([
    array("h", (random.randint(-800,800)
    for _ in range(n))).tobytes()
    for _ in range(50)
])

silent = bytes(2*n)
mute = False

def play(buf, frames, timing, status):
    buf[:] = silent if mute else next(noise)

vad = webrtcvad.Vad(1)

try:
    with sd.RawOutputStream(
        device=out,
        samplerate=rate,
        channels=1,
        dtype="int16",
        blocksize=n,
        callback=play
    ):
        for mute in (False, True, False):
            print("SILENT" if mute else "SOUND ON")
            time.sleep(2)

        with sd.RawInputStream(
            device=mic,
            samplerate=16000,
            channels=1,
            dtype="int16",
            blocksize=320
        ) as src:

            print("AURIS ACTIVE")
            until = 0

            while True:
                votes = peak = 0

                for _ in range(5):
                    raw, _ = src.read(320)
                    b = bytes(raw)
                    peak = max(peak, max(map(abs, array("h", b))))
                    votes += vad.is_speech(b, 16000)

                if votes >= 2:
                    until = time.monotonic() + 1.5

                mute = time.monotonic() < until
                state = "MUTED" if mute else "PLAYING"

                print(
                    f"\rMic: {peak:5} | Speech: {votes}/5 | {state:8}",
                    end="",
                    flush=True
                )

except KeyboardInterrupt:
    print("\nStopped")
