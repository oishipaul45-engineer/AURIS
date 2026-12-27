from pocketsphinx import Decoder
from pathlib import Path
from array import array
from statistics import median
import webrtcvad
import asyncio
import sys
import sounddevice as sd

from winrt.windows.media.control import (
    GlobalSystemMediaTransportControlsSessionManager as Manager,
    GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status
)

import winrt.windows.foundation.collections

print("=" * 50)
print("       AURIS - SELECTIVE LISTENING")
print("=" * 50)

d = Decoder(lm=None, loglevel="ERROR")

d.add_word("oishee", "OY SH IY")
d.add_word("oshee", "OW SH IY")

kw = Path("auris_calls.kws")

kw.write_text(
    "hey /1e-7/\n"
    "oishi /1e-8/\n"
    "oishee /1e-8/\n"
    "oshee /1e-8/\n"
)

d.add_kws("calls", str(kw))
d.activate_search("calls")

def rms(raw):
    return (sum(
        x*x for x in array("h",raw)
    )/320)**0.5

def stream(src, gate, solo=True):

    vad = webrtcvad.Vad(2)
    d.start_utt()

    mask = []
    last = -100

    while True:

        block = bytes(src.read(1600)[0])

        for i in range(0,3200,640):
            raw = block[i:i+640]

            mask.extend([
                vad.is_speech(raw,16000)
                and rms(raw)>gate
            ]*2)

        d.process_raw(block,False,False)

        call = None

        matches = list(d.seg()) if d.hyp() else []

        hey = [
            m.end_frame for m in matches
            if m.word.strip()=="hey"
            and m.end_frame-m.start_frame>=8
        ]

        for m in matches:

            a,b = m.start_frame,m.end_frame

            if (
                m.word.strip()=="hey"
                or b<=last
                or not 20<=b-a<=120
            ):
                continue

            if any(-3<=a-h<=19 for h in hey):
                call = "Hey Oishi"

            elif solo and len(mask)>=b+65 and a>=30:

                before = mask[a-30:a-9]
                after = mask[b+23:b+65]

                if (
                    sum(before)<=2
                    and sum(after)<=4
                    and sum(mask[a:b+5])>=10
                ):
                    call = "Oishi"

            if call:
                last = b+70
                break

        yield call, sum(mask[-10:])>=4

        if len(mask)>=3000:
            d.end_utt()
            d.start_utt()
            mask = []
            last = -100


async def main():

    manager = await Manager.request_async()

    players = [
        p for p in manager.get_sessions()
        if p.get_playback_info().playback_status
        == Status.PLAYING
    ]

    if len(players)!=1:
        print("Play one Spotify song or YouTube video and rerun.")
        return

    player = players[0]

    print("Connected:", player.source_app_user_model_id)

    mic = next((
        i for i,x in enumerate(sd.query_devices())
        if x["max_input_channels"]
        and "Microphone Array" in x["name"]
        and sd.query_hostapis(x["hostapi"])["name"]=="MME"
    ),None)

    if mic is None:
        print("Laptop microphone not found")
        return

    solo = "--solo" in sys.argv

    with sd.RawInputStream(
        device=mic,
        samplerate=16000,
        channels=1,
        dtype="int16",
        blocksize=320
    ) as src:

        print("Calibrating... Stay quiet for 3 seconds")

        gate = max(
            30,
            2*median(
                rms(bytes(src.read(320)[0]))
                for _ in range(150)
            )
        )

        print("\nAURIS ONLINE")
        print("Personalised for Oishi")

        if solo:
            print("Listening for Hey Oishi or Oishi alone")
        else:
            print("Listening for Hey Oishi only")

        paused = False
        quiet = ticks = 0

        for call, talking in stream(src,gate,solo):

            await asyncio.sleep(0)

            if paused:

                ticks += 1
                quiet = 0 if talking or call else quiet+1

                if (
                    ticks%5==0
                    and player.get_playback_info().playback_status
                    != Status.PAUSED
                ):
                    paused = False

                elif quiet>=20:

                    paused = False

                    if (
                        player.get_playback_info().playback_status
                        == Status.PAUSED
                    ):
                        ok = await player.try_play_async()

                        print(
                            "Conversation ended - Resume requested"
                            if ok else "Resume manually"
                        )

            elif (
                call
                and player.get_playback_info().playback_status
                == Status.PLAYING
            ):

                paused = await player.try_pause_async()

                quiet = ticks = 0

                print(
                    call,
                    "- Pause requested"
                    if paused else "- Pause refused"
                )

try:
    asyncio.run(main())

except KeyboardInterrupt:
    print("AURIS stopped")
