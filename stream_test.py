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

vad = webrtcvad.Vad(1)
until = 0

try:
    with sd.RawOutputStream(
        device=out,
        samplerate=rate,
        channels=1,
        dtype="int16",
        blocksize=n,
        callback=play
    ) as speaker:

        print("PLAYING - wait two seconds")
        time.sleep(2)

        with sd.RawInputStream(
            device=mic,
            samplerate=16000,
            channels=1,
            dtype="int16",
            blocksize=320
        ) as src:

            print("Say hello, then stay quiet")

            while True:
                votes = sum(
                    vad.is_speech(bytes(src.read(320)[0]), 16000)
                    for _ in range(5)
                )

                if votes >= 2:
                    until = time.monotonic() + 4

                    if speaker.active:
                        speaker.abort()
                        print("STOPPED | Output active:", speaker.active)

                elif not speaker.active and time.monotonic() >= until:
                    speaker.start()
                    print("PLAYING | Output active:", speaker.active)

except KeyboardInterrupt:
    print("AURIS stopped")
