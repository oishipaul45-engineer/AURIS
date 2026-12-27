"""Local, in-memory speech synthesis for training a short name. No microphone or network."""
import numpy as np, ctypes as c
from pathlib import Path
import espeakng_loader as loader

def fit(name,sound,spectrum,features,stop,progress):
    engine=loader.load_library()
    if engine is None:raise RuntimeError("Speech synthesizer unavailable")
    rate=engine.espeak_Initialize(2,0,loader.get_data_path().encode(),0)
    if rate<=0:raise RuntimeError("Speech synthesizer failed to start")
    pieces=[]
    @c.CFUNCTYPE(c.c_int,c.c_void_p,c.c_int,c.c_void_p)
    def receive(buf,size,event):
        if size>0 and buf:pieces.append(c.string_at(buf,size*2))
        return 0
    engine.espeak_SetSynthCallback(receive)
    rng=np.random.default_rng(1884)
    def voice(lang,text,variant):
        if stop.is_set():raise InterruptedError()
        pieces.clear()
        if engine.espeak_SetVoiceByName((lang+variant).encode())!=0:raise ValueError("Speech language unavailable")
        engine.espeak_SetParameter(1,int(rng.integers(127,200)),0)
        engine.espeak_SetParameter(3,int(rng.integers(30,66)),0)
        text=text.encode()
        if engine.espeak_Synth(text,len(text)+1,0,1,0,1,None,None):raise ValueError("Pronunciation unavailable")
        a=np.frombuffer(b''.join(pieces),dtype='int16')
        if len(a)<500:raise ValueError("Enter a pronunciation with English letters")
        v=np.interp(np.arange(0,len(a),rate/16000*rng.uniform(.86,1.16)),np.arange(len(a)),a)
        v[190:]+=v[:-190]*rng.uniform(-.3,.3)
        v+=rng.normal(0,np.std(v)*rng.uniform(.001,.07),len(v))
        return v
    samples=[
    ("en-us","good morning hello hey how are you"),
    ("en","where is the next train are you going home"),
    ("en-us","is she still here who are you talking to"),
    ("en-us","they asked me to call you back tomorrow"),
    ("en","see you later did you have a good day"),
    ("en-us","we really should leave let's go outside"),
    ("en","will you be there do you hear me"),
    ("en-us","it was nice to meet you see you soon"),
    ("en","hello everyone are we going to class"),
    ("en-us","here is the thing I was telling you about"),
    ("bn","কেমন আছিস আজকে কি করছিস একটু শোন"),
    ("bn","কালকে স্কুলে যাবি কি আর কে আসবে"),
    ("hi","क्या कर रहे हो आज चलोगे कैसे हो"),
    ("hi","आज क्या प्लान है तुम घर पर हो"),
    ("en-us","hey Oishi hello Oishi what are you doing")]
    words=[]
    if name.isascii():words.extend([('en-us',name),('en',name)])
    if any(0x980<=ord(ch)<0xa00 for ch in name):words.extend([('bn',name)]*2)
    if any(0x900<=ord(ch)<0x980 for ch in name):words.extend([('hi',name)]*2)
    if sound:words.extend([('en-us',sound),('en',sound)])
    if not words:raise ValueError("Add the pronunciation of your name.")
    pos=[];neg=[]
    for j,var in enumerate(['+f1','+m1','+f2','+m2','+f4','+m4','+f5','+m5']):
        progress(5+8*j)
        bg=[]
        for lang,t in samples:
            if name.lower() in t.lower().split():continue
            x=voice(lang,t,var)
            bg.append(x)
            f=spectrum(np.pad(x,(1400,1400)))
            length=rng.integers(22,min(94,len(f)-1),56)
            starts=(rng.random(len(length))*(len(f)-length)).astype(int)
            ix=starts[:,None]+np.rint(np.linspace(0,length-1,36).T).astype(int)
            neg.append(f[ix].reshape(-1,12,3,19).mean(2))
        bg=np.concatenate(bg)
        for m in range(112):
            lang,t=words[m%len(words)]
            x=voice(lang,t,var)
            i,k=rng.integers(0,len(bg)-8000,2)
            f=spectrum(np.r_[bg[i:i+8000]*rng.uniform(0,1.15),x,bg[k:k+8000]*rng.uniform(0,1.15)])
            n=len(x)/160
            ix=np.rint(49+np.linspace(rng.uniform(-.09,.09),rng.uniform(.88,1.08),36)*n).astype(int)
            pos.append(f[np.clip(ix,0,len(f)-1)].reshape(12,3,-1).mean(1))
    engine.espeak_Terminate()
    X=features(np.concatenate([np.stack(pos),*neg]))
    Y=(np.arange(len(X))<len(pos)).astype('float32')[:,None]
    params=[rng.normal(0,.073,(228,32)).astype('float32'),np.zeros(32,'f'),rng.normal(0,.21,(32,1)).astype('f'),np.zeros(1,'f')]
    m=[np.zeros_like(w) for w in params];v=[i.copy() for i in m]
    for epoch in range(24):
        if stop.is_set():raise InterruptedError()
        if epoch%4==0:progress(70+epoch)
        idx=rng.permutation(len(X))
        for j in range(0,len(idx),192):
            ids=idx[j:j+192]
            x=X[ids]
            A,a,B,b=params
            h=np.maximum(x@A+a,0)
            dz=(1/(1+np.exp(-np.clip(h@B+b,-40,40)))-Y[ids])/len(x)
            dh=(dz@B.T)*(h>0)
            for k,g in enumerate((x.T@dh,dh.sum(0),h.T@dz,dz.sum(0))):
                m[k]=.9*m[k]+.1*g;v[k]=.999*v[k]+.001*g*g
                params[k]-=.002*m[k]/(np.sqrt(v[k])+1e-7)
    return params