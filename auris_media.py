import asyncio, sounddevice as sd, webrtcvad
from statistics import median
from array import array
import winrt.windows.foundation.collections

from winrt.windows.media.control import (
    GlobalSystemMediaTransportControlsSessionManager as Manager,
    GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status
)

async def main():
    manager = await Manager.request_async()

    players = [
        p for p in manager.get_sessions()
        if p.get_playback_info().playback_status == Status.PLAYING
    ]

    if len(players) != 1:
        print("Play just one video or song, then rerun AURIS.")
        print("Active players:", [
            p.source_app_user_model_id for p in players
        ])
        return

    player = players[0]

    print("=" * 45)
    print("       AURIS - MEDIA ENGINE")
    print("=" * 45)
    print("Connected:", player.source_app_user_model_id)

    mic = next((
        i for i,d in enumerate(sd.query_devices())
        if d["max_input_channels"]
        and "Microphone Array" in d["name"]
        and sd.query_hostapis(d["hostapi"])["name"] == "MME"
    ), None)

    if mic is None:
        print("Laptop mic not found.")
        return

    vad = webrtcvad.Vad(2)

    with sd.RawInputStream(
        device=mic,
        samplerate=16000,
        channels=1,
        dtype="int16",
        blocksize=320
    ) as src:

        def read():
            raw = bytes(src.read(320)[0])
            rms = (sum(x*x for x in array("h", raw))/320)**0.5
            return rms, vad.is_speech(raw, 16000)

        print("Calibrating... Stay quiet for 3 seconds")

        gate = max(30, 2*median(
            read()[0] for _ in range(150)
        ))

        print("AURIS ONLINE")
        print("Listening for conversations...")

        paused = False
        voice = quiet = 0

        while True:
            await asyncio.sleep(0)

            hits = sum(
                v and r > gate
                for r,v in (read() for _ in range(5))
            )

            voice = voice+1 if hits >= 3 else 0
            quiet = quiet+1 if hits < 2 else 0

            if not paused and voice == 2:
                if player.get_playback_info().playback_status == Status.PLAYING:
                    paused = await player.try_pause_async()

                    print(
                        "Speech detected - Pause requested"
                        if paused else "Player refused pause"
                    )

            elif paused and quiet >= 20:
                paused = False

                if player.get_playback_info().playback_status == Status.PAUSED:
                    ok = await player.try_play_async()

                    print(
                        "Conversation ended - Resume requested"
                        if ok else "Resume manually"
                    )

try:
    asyncio.run(main())

except KeyboardInterrupt:
    print("AURIS stopped")
