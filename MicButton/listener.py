"""Microphone and Windows media worker. The tray UI owns this child process."""
from pathlib import Path
import sys, json, time, asyncio, threading, re, os
os.environ["OPENBLAS_NUM_THREADS"]="1"
HERE=Path(__file__).resolve().parent
os.chdir(HERE)
d=Path('sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01')
stop=threading.Event()
def tell(mode,msg,**fields):
    print(json.dumps(dict(mode=mode,msg=msg,**fields)),flush=True)

def spellings(name,sound):
    def clean(text):
        return ' '.join(re.sub("[^A-Za-z ]"," ",text).upper().split())
    words=[]
    if name.isascii():words.append(clean(name))
    if sound:words.append(clean(sound))
    special=name.casefold() in ('oishi','ঐশী','ওইশি','ओइशी','ओयशी')
    if special:words.extend(['OISHI','OY SHE','OI SHE'])
    items=list(dict.fromkeys(w for w in words if 2<=len(w.replace(" ",""))<=36))
    if not items and any(0x900<=ord(ch)<0xa00 for ch in name):
        return [],False
    if not items:raise ValueError('Add a pronunciation using English letters.')
    return items,special

def check_model():
    files=['tokens.txt','bpe.model']+[x+'-epoch-12-avg-2-chunk-16-left-64.int8.onnx' for x in ('encoder','decoder','joiner')]
    if all((d/f).is_file() for f in files):return
    import urllib.request, hashlib, tarfile
    url="https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/"+d.name+".tar.bz2"
    tell('starting','Downloading the speech model for first use...')
    with urllib.request.urlopen(url,timeout=35) as response:
        data=response.read(20_000_000)
    if hashlib.sha256(data).hexdigest()!='f170013b4716e41b62b9bfd809687c207cef798ef9bc6534d524e17af9b6561a':
        raise RuntimeError("The model download was incomplete. Check your connection.")
    import io
    d.mkdir(exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data),mode='r:bz2') as bundle:
        for f in files:
            temp=d/(f+'.tmp')
            temp.write_bytes(bundle.extractfile(d.name+'/'+f).read())
            temp.replace(d/f)

def make_model(name,sound):
    import sentencepiece,sherpa_onnx,tempfile
    check_model()
    words,special=spellings(name,sound)
    if not words:return None,False
    sp=sentencepiece.SentencePieceProcessor(model_file=str(d/'bpe.model'))
    lines=[]
    for w in words:
        tokens=sp.encode(w,out_type=str)
        if '<unk>' not in tokens:
            lines.append(' '.join(tokens)+' @NAME')
    if not lines:raise ValueError('Enter a pronunciation in English letters.')
    def model(kind):
        return str(next(d.glob(kind+'-*.int8.onnx')))
    # Use an ASCII relative path for compatibility with Windows ONNX builds.
    with tempfile.TemporaryDirectory(dir='.') as folder:
        f=Path(folder).relative_to(HERE)/'words.txt'
        f.write_text('\n'.join(lines)+'\n',encoding='utf-8')
        engine=sherpa_onnx.KeywordSpotter(tokens=str(d/'tokens.txt'),keywords_file=str(f),
            encoder=model('encoder'),decoder=model('decoder'),joiner=model('joiner'),
            num_threads=1,max_active_paths=8,keywords_score=1.6,keywords_threshold=.10)
    return engine,special

import numpy as np, webrtcvad
# Quantized neural network weights trained on synthetic en, bn and hi speech.
# Data only, one scale and a signed byte per weight, no object deserialization.
import base64
params=base64.b64decode(b'''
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
AZIeXEocqKCrrZ8+txEAsZ+BoxnNHybekzp/
''')
def layer(shape):
    global params
    scale=np.frombuffer(params,dtype='<f4',count=1)[0]
    n=int(np.prod(shape))
    v=np.frombuffer(params,dtype='i1',offset=4,count=n).reshape(shape)*scale
    params=params[n+4:]
    return v
A,a,B,b=[layer(shape) for shape in [(228,32),(32,),(32,1),(1,)]]
import numpy as np
bands=np.array([1,4,6,8,10,13,16,19,23,27,32,38,45,54,64,76,90,107,128])
def spectrum(x):
    f=np.lib.stride_tricks.sliding_window_view(x,400)[::160]
    p=np.abs(np.fft.rfft(f*np.hanning(400),512))
    return np.log(np.add.reduceat(p,bands,axis=1)+1.)
def features(w):
    w=w-w.mean(1,keepdims=True)
    w-=.82*w.mean(2,keepdims=True)
    return (w/(np.sqrt((w*w).mean((1,2),keepdims=True))+.12)).reshape(len(w),-1).astype('float32')
def windows(f,step=2):
    allw=[]
    for n in (25,33,43,56,73,90):
        ends=np.arange(len(f)-1,len(f)-11,-step)[:,None,None]
        offsets=np.linspace(n-1,0,36).round().astype(int).reshape(1,12,3)
        if len(ends):allw.append(f[ends-offsets].mean(2))
    return features(np.concatenate(allw))

def local_profile(name,sound,special):
    if special:return (A,a,B,b)
    profile=Path(os.environ.get("LOCALAPPDATA",str(HERE)))/"AurisQuick"/"profile.npz"
    profile.parent.mkdir(parents=True,exist_ok=True)
    ident=json.dumps([name,sound,1])
    try:
        with np.load(profile,allow_pickle=False) as data:
            if str(data["key"])==ident:
                return tuple(data[k] for k in ("W","bias","out","base"))
    except (OSError,ValueError,KeyError):pass
    from train_name import fit
    params=fit(name,sound,spectrum,features,stop,lambda n:tell("starting",f"Preparing {name} locally... {n}%"))
    tmp=profile.with_suffix(".temp.npz")
    np.savez(tmp,key=ident,W=params[0],bias=params[1],out=params[2],base=params[3])
    tmp.replace(profile)
    return params

class Calls:
    def __init__(self,k,special,params):
        self.params=params
        self.k,self.special=k,special
        self.stream=k.create_stream() if k else None
        self.vad=webrtcvad.Vad(2)
        self.quiet=20
        self.buf=np.zeros(17600,dtype='int16')
        self.cooldown=0

    def feed(self,x):
        k=self.k
        hits=sum(self.vad.is_speech(a.tobytes(),16000) for a in x.reshape(5,320))
        self.quiet=0 if hits>=2 else self.quiet+1
        self.buf[:-1600]=self.buf[1600:]
        self.buf[-1600:]=x.ravel()
        if k:self.stream.accept_waveform(16000,x.flatten().astype("float32")/32768)
        found=False
        while k and k.is_ready(self.stream):
            k.decode_stream(self.stream)
            if k.get_result(self.stream):
                found=True
                k.reset_stream(self.stream)
        if self.cooldown:
            self.cooldown-=1
            return ""
        if not found and np.max(np.abs(self.buf[-8000:].astype(float)))>=90:
            A,a,B,b=self.params
            z=windows(spectrum(self.buf))
            value=(np.maximum(z@A+a,0)@B+b).max()
            found=value>=(2.8 if self.special else 5.0)
        if found:
            self.cooldown=8
            return True
        return ""

class Playback:
    def __init__(self,manager,status):
        self.manager=manager
        self.status=status
        self.owned=None
        self.since=None
        self.detail=None

    def current(self):
        players=[s for s in self.manager.get_sessions() if s.get_playback_info().playback_status==self.status.PLAYING]
        return players[0] if len(players)==1 else None

    async def hit(self):
        if self.owned is not None:return
        player=self.current()
        if player is None:
            tell('waiting','Name heard. Play just one media source.',heard=True)
        elif await player.try_pause_async():
            self.owned=player
            self.since=time.monotonic()
            tell('paused','Paused. Waiting for two quiet seconds.',heard=True)
        else:tell('listening','Name heard. The player declined the pause.',heard=True)

    async def step(self,quiet):
        if self.owned is None:return
        p=self.owned
        state=p.get_playback_info().playback_status
        if state!=self.status.PAUSED:
            if time.monotonic()-self.since>.65:
                self.owned=None
                tell('listening','Playback changed. Listening again.')
            return
        if quiet>=20:
            self.owned=None
            if any(s.get_playback_info().playback_status==self.status.PLAYING for s in self.manager.get_sessions()):
                tell('waiting','Another player started. Original left paused.')
            else:
                ok=await p.try_play_async()
                tell('listening','Music resumed.' if ok else 'Resume in the player.')

async def monitor(name,sound):
    import sounddevice as sd
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as Manager,
        GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status)
    import winrt.windows.foundation.collections
    mic=next((i for i,m in enumerate(sd.query_devices()) if m["max_input_channels"] and
              'microphone array' in m['name'].lower() and sd.query_hostapis(m['hostapi'])['name']=='MME'),None)
    if mic is None:mic=int(sd.default.device[0])
    if mic<0:raise RuntimeError("No microphone found. Check Windows microphone access.")
    engine,special=make_model(name,sound)
    params=local_profile(name,sound,special)
    if stop.is_set():return
    ctl=Playback(await Manager.request_async(),Status)
    last=None
    while not stop.is_set():
        player=ctl.current()
        if player is None:
            if last!='waiting':tell('waiting','Waiting for a single player. Mic off.')
            last='waiting'
            await asyncio.sleep(.45)
            continue
        det=Calls(engine,special,params)
        with sd.InputStream(device=mic,samplerate=16000,channels=1,dtype='int16') as stream:
            last='listening'
            tell('listening','Listening for '+name+' in '+player.source_app_user_model_id)
            n=0
            while not stop.is_set():
                await asyncio.sleep(0)
                x,gap=stream.read(1600)
                if stop.is_set():break
                if gap:det=Calls(engine,special,params)
                if det.feed(x):
                    det.quiet=0
                    if not stop.is_set():await ctl.hit()
                if stop.is_set():break
                await ctl.step(det.quiet)
                n+=1
                if n%5==0 and ctl.owned is None and ctl.current() is None:break

if __name__=='__main__':
    try:
        if '--prepare' in sys.argv:check_model()
        else:
            cfg=json.loads(sys.stdin.buffer.readline())
            def check_parent():
                os.read(sys.stdin.fileno(),1)
                stop.set()
            threading.Thread(target=check_parent,daemon=True).start()
            asyncio.run(monitor(cfg['name'],cfg['sound']))
    except InterruptedError:pass
    except (Exception,SystemExit) as exc:
        tell('error',str(exc) or 'Cannot open the microphone or player.')
        sys.exit(1)