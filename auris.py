import sounddevice as sd
import webrtcvad
import time
import random
from array import array
from itertools import cycle

print("=" * 48)
print("           A U R I S  v1.0")
print("       Intelligent Audio Engine")
print("=" * 48)

print("\nAvailable microphones:\n")

for i, device in enumerate(sd.query_devices()):
    if device["max_input_channels"] > 0:
        if sd.query_hostapis(device["hostapi"])["name"] == "MME":
            print(f"[{i}] {device['name']}")

choice = input("\nSelect microphone number: ").strip()
mic = int(choice) if choice else None

vad = webrtcvad.Vad(2)
until = 0
detections = 0
previous = False

noise = [
    array("h", (random.randint(-800, 800) for _ in range(320)))
    for _ in range(100)
]

blocks = cycle([
    (a.tobytes(), array("h", (x // 8 for x in a)).tobytes())
    for a in noise
])

def play(out, frames, timing, status):
    normal, soft = next(blocks)
    out[:] = soft if time.monotonic() < until else normal

config = dict(
    samplerate=16000,
    channels=1,
    dtype="int16",
    blocksize=320
)

print("\nAURIS ENGINE ONLINE")
print("Microphone connected")
print("Speech detection enabled")
print("Press Ctrl+C to stop\n")

try:
    with sd.RawInputStream(device=mic, **config) as source, \
         sd.RawOutputStream(callback=play, **config):

        while True:
            votes = 0

            for _ in range(5):
                data, _ = source.read(320)
                votes += vad.is_speech(bytes(data), 16000)

            if votes >= 3:
                until = time.monotonic() + 1.2

            active = time.monotonic() < until

            if active and not previous:
                detections += 1

            previous = active

            if active:
                state = "SPEECH DETECTED | Audio reduced"
            else:
                state = "LISTENING       | Normal audio"

            print(
                f"\r{state} | Interruptions: {detections}   ",
                end="",
                flush=True
            )

except KeyboardInterrupt:
    print("\n\nAURIS stopped.")
    print(f"Total interruptions: {detections}")

except Exception as error:
    print(f"\nAudio error: {error}")
