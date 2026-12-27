from pathlib import Path
import numpy as np
import sounddevice as sd
import sys, time

profile = Path(__file__).with_name("hey_oishi.npz")

mic = next((i for i,x in enumerate(sd.query_devices())
    if x["max_input_channels"] and "Microphone Array" in x["name"]
    and sd.query_hostapis(x["hostapi"])["name"]=="MME"),None)

if mic is None:
    raise SystemExit("Laptop microphone unavailable")

def pattern(x):
    f=x.astype(float).reshape(-1,320)
    e=np.sqrt((f*f).mean(axis=1))
    ix=np.flatnonzero(e>max(25,np.percentile(e,15)*2.7,e.max()*.09))
    if len(ix)<9 or ix[-1]-ix[0]>85:
        return None

    f=f[ix[0]:ix[-1]+1]
    spec=abs(np.fft.rfft(f*np.hanning(320)))[:,1:]
    bands=[0,3,6,9,12,16,20,25,31,38,46,56,68,83,101,124]
    z=np.log1p(np.add.reduceat(spec,bands,axis=1))
    z-=z.mean(1,keepdims=True)
    z-=z.mean(0)
    z/=np.linalg.norm(z,axis=1,keepdims=True)+1e-6
    z=z[2:]+z[1:-1]+z[:-2]
    z=z[np.linspace(0,len(z)-1,32).round().astype(int)]
    return z/(np.linalg.norm(z)+1e-6)

def score(p,refs):
    if p is None:return 0.
    padded=np.pad(p,((3,3),(0,0)))
    return max(0.,max((refs*padded[i:i+32]).sum((1,2)).max() for i in range(7)))

def capture(text):
    for _ in range(3):
        print("Get ready:",text,flush=True)
        time.sleep(1)

        with sd.InputStream(device=mic,samplerate=16000,
                            channels=1,dtype="int16") as s:
            print("SAY NOW:",text,flush=True)
            x,overflow=s.read(40000)

        p=pattern(x)
        if p is not None and not overflow:return p
        print("Retry once, clearly, without extra words.")

    raise SystemExit("No usable short phrase. Check microphone or room noise.")

if not profile.exists() or "--train" in sys.argv:

    refs=np.stack([capture("Hey Oishi") for _ in range(3)])

    neg=max(score(capture(t),refs) for t in [
        "Hey, how are you?",
        "Oishi is here",
        "Oishi"
    ])

    pos=score(capture("Hey Oishi"),refs)
    gate=max(.44,neg+.08,.78*pos)

    print(f"Call {pos:.2f} | Other {neg:.2f} | Threshold {gate:.2f}")

    if pos<gate+.02:
        raise SystemExit("Too close. No new profile saved.")

    np.savez(profile,refs=refs,gate=gate)
    input("Profile saved. Play one song in your earbuds, then press Enter.")

else:
    with np.load(profile) as z:
        refs,gate=z["refs"],float(z["gate"])

import asyncio, webrtcvad

from winrt.windows.media.control import (
    GlobalSystemMediaTransportControlsSessionManager as Manager,
    GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status
)

import winrt.windows.foundation.collections

async def run():
    manager=await Manager.request_async()

    players=[p for p in manager.get_sessions()
             if p.get_playback_info().playback_status==Status.PLAYING]

    if len(players)!=1:
        print("Play one song or video and run again.")
        return

    player=players[0]

    print("Listening for Hey Oishi |",player.source_app_user_model_id)

    vad=webrtcvad.Vad(2)
    buf=np.zeros(40000,dtype="int16")
    paused=False
    quiet=20

    with sd.InputStream(device=mic,samplerate=16000,
                        channels=1,dtype="int16") as s:
        while True:
            await asyncio.sleep(0)
            data,overflow=s.read(1600)

            if overflow:
                buf.fill(0)
                print("Audio gap")

            buf[:-1600]=buf[1600:]
            buf[-1600:]=data[:,0]

            hits=sum(
                vad.is_speech(a.tobytes(),16000)
                and np.max(abs(a.astype(float)))>80
                for a in data.reshape(5,320)
            )

            quiet=0 if hits>=2 else quiet+1

            if paused and quiet>=20:
                paused=False
                if player.get_playback_info().playback_status==Status.PAUSED:
                    print("Resume request:",await player.try_play_async())

            elif not paused and quiet==3:
                value=score(pattern(buf),refs)

                print(f"Match {value:.2f} | Need {gate:.2f}")

                if value>=gate and player.get_playback_info().playback_status==Status.PLAYING:
                    paused=await player.try_pause_async()
                    print("Pause request:",paused)
                    if paused:quiet=0

try:
    asyncio.run(run())
except KeyboardInterrupt:
    print("Stopped")
