from pathlib import Path
import numpy as np
import sounddevice as sd
import asyncio, webrtcvad, sherpa_onnx, sentencepiece
from winrt.windows.media.control import (
    GlobalSystemMediaTransportControlsSessionManager as Manager,
    GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status
)
import winrt.windows.foundation.collections

d=Path("sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01")
if not (d/"tokens.txt").exists():
    import urllib.request, hashlib, tarfile
    archive=d.name+".tar.bz2"
    print("Getting the English speech model...")
    urllib.request.urlretrieve("https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/"+archive,archive)
    if hashlib.sha256(Path(archive).read_bytes()).hexdigest()!="f170013b4716e41b62b9bfd809687c207cef798ef9bc6534d524e17af9b6561a":
        raise SystemExit("Unexpected model download. Stopping.")
    with tarfile.open(archive) as bundle:
        bundle.extractall(filter="data")
bpe=sentencepiece.SentencePieceProcessor(model_file=str(d/"bpe.model"))
lines=[]
for g in ["HEY","HELLO","HI","GOOD MORNING",""]:
    for n in ["OISHI","OY SHE","OI SHE"]:
        words=(g+" "+n).strip()
        label=(g+" OISHI").strip().replace(" ","_")
        lines.append(" ".join(bpe.encode(words,out_type=str))+" @"+label)
Path("oishi_calls.txt").write_text("\n".join(lines)+"\n",encoding="utf8")

def model(name):
    return str(next(d.glob(name+"-*.int8.onnx")))

k=sherpa_onnx.KeywordSpotter(
    tokens=str(d/"tokens.txt"),keywords_file="oishi_calls.txt",
    encoder=model("encoder"),decoder=model("decoder"),joiner=model("joiner"),
    num_threads=1,max_active_paths=8,keywords_score=1.6,keywords_threshold=.10)

class Calls:
    def __init__(self):
        self.stream=k.create_stream()
        self.vad=webrtcvad.Vad(2)
        self.quiet=20
        self.span=self.pending=0

    def feed(self,x):
        hits=sum(self.vad.is_speech(a.tobytes(),16000) for a in x.reshape(5,320))
        if hits>=2:
            if self.quiet>=5:
                self.span=self.pending=0
            self.span+=1+self.quiet if self.span else 1
            self.quiet=0
        else:
            self.quiet+=1
        self.stream.accept_waveform(16000,x.flatten().astype("float32")/32768)
        while k.is_ready(self.stream):
            k.decode_stream(self.stream)
            word=k.get_result(self.stream)
            if word:
                k.reset_stream(self.stream)
                if word!="OISHI":
                    self.pending=0
                    return word
                self.pending=6
        if self.pending:
            self.pending-=1
            if self.quiet>=4:
                self.pending=0
                if 2<=self.span<=11 and self.quiet<=8:
                    return "OISHI"
        return ""

async def run():
    mic=next((i for i,m in enumerate(sd.query_devices())
              if m["max_input_channels"] and "Microphone Array" in m["name"]
              and sd.query_hostapis(m["hostapi"])["name"]=="MME"),None)
    if mic is None:
        raise SystemExit("Laptop microphone unavailable")
    manager=await Manager.request_async()
    players=[p for p in manager.get_sessions()
             if p.get_playback_info().playback_status==Status.PLAYING]
    if len(players)!=1:
        raise SystemExit("Play exactly one song or video, then run again.")
    player=players[0]
    print("Listening for Oishi |",player.source_app_user_model_id)
    detector=Calls()
    paused=False
    with sd.InputStream(device=mic,samplerate=16000,channels=1,dtype="int16") as s:
        while True:
            await asyncio.sleep(0)
            x,overflow=s.read(1600)
            if overflow:
                detector=Calls()
                print("Audio gap")
            call=detector.feed(x)
            if call:
                print("Heard",call.replace("_"," "))
                if not paused and player.get_playback_info().playback_status==Status.PLAYING:
                    paused=await player.try_pause_async()
                    print("Pause request:",paused)
                detector.quiet=0
            elif paused and detector.quiet>=20:
                paused=False
                if player.get_playback_info().playback_status==Status.PAUSED:
                    print("Resume request:",await player.try_play_async())

if __name__=="__main__":
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        print("Stopped")
