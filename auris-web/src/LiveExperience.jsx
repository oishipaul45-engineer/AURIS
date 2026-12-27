import React,{useEffect,useRef,useState} from "react";
import {AudioLines,Mic,MicOff,Volume2,Upload,Music,Play,Pause} from "lucide-react";

// AURIS instant names v1
// Keep matching bounded to whole words. Never trigger on a substring such as Ann in Joanne.
function tokens(s){
  return s.normalize("NFKC").toLowerCase().replace(/[’']/g,"").match(/[\p{L}\p{M}\p{N}]+/gu)||[];
}
const groups=[
 ["gungun","goongoon","গুনগুন","গুণগুণ","गुनगुन"],
 ["chini","cheeni","chinee","cheenee","চিনি","চীনি","चीनी","चिनी"],
 ["oishi","oyshi","oishee","oyshee","ঐশী","ওইশি","ओइशी"]
];
function key(s){
  return s.normalize("NFD").replace(/[\u0300-\u036f]/g,"").replace(/ee/g,"i").replace(/oo/g,"u")
   .replace(/ph/g,"f").replace(/aa/g,"a").replace(/([a-z])\1+/g,"$1");
}
function parse(s){
  return s.split(/[,;，]+/).map(n=>n.trim()).filter(n=>tokens(n).join("").length>=2);
}
function matchName(input,phrase){
  const words=tokens(phrase);
  for(const name of parse(input)){
    const parts=tokens(name), raw=parts.join("");
    const options=groups.find(g=>g.includes(raw))||[raw];
    for(let i=0;i<words.length;i++){
      let w="";
      for(let j=i;j<Math.min(words.length,i+parts.length+2);j++){
        w+=words[j];
        if(options.includes(w) || (w.length>=5 && raw.length>=5 && key(w)===key(raw)))return name;
      }
    }
  }
  return "";
}
function time(t){
  return Math.floor(t/60)+":"+String(Math.floor(t%60)).padStart(2,"0");
}

export default function LiveExperience(){
  const audio=useRef(null), session=useRef(null), typed=useRef(""), url=useRef("");
  const [name,setName]=useState(""), [lang,setLang]=useState("en-IN");
  const [track,setTrack]=useState("Beyond Listening"),[playing,setPlaying]=useState(false);
  const [current,setCurrent]=useState(0),[duration,setDuration]=useState(0),[volume,setVolume]=useState(.45);
  const [state,setState]=useState("off"),[message,setMessage]=useState("Whose name should I listen for?");
  const [heard,setHeard]=useState(""),[logs,setLogs]=useState([]),[left,setLeft]=useState(null);
  const [bars,setBars]=useState(Array(64).fill(3));
  const log=msg=>setLogs(old=>[{msg,at:new Date().toLocaleTimeString()},...old].slice(0,5));
  function cleanup(){
    const s=session.current;
    session.current=null;
    if(!s)return;
    clearTimeout(s.restart);cancelAnimationFrame(s.frame);
    try{s.rec?.abort()}catch{}
    s.mic?.getTracks().forEach(t=>t.stop());
    s.ctx?.close().catch(()=>{});
  }
  useEffect(()=>{
    const a=audio.current;
    url.current=createDemoTrack();
    a.src=url.current;a.volume=.45;
    return ()=>{cleanup();a.pause();URL.revokeObjectURL(url.current)};
  },[]);
  function stop(msg="Microphone off"){
    cleanup();setState("off");setLeft(null);setHeard("");setBars(Array(64).fill(3));
    setMessage(msg);log(msg);
  }
  function listen(s){
    if(session.current!==s)return;
    const rec=new s.API();
    s.rec=rec;
    const valid=()=>session.current===s && s.rec===rec;
    rec.lang=s.lang;rec.continuous=true;rec.interimResults=true;rec.maxAlternatives=5;
    rec.onstart=()=>{
      if(!valid())return;
      setState("on");if(!s.owned)setMessage("Listening for "+typed.current.trim());
    };
    rec.onresult=e=>{
      if(!valid())return;
      s.lastVoice=performance.now();s.retries=0;
      for(let i=e.resultIndex;i<e.results.length;i++){
        const result=e.results[i];
        if(s.seen.has(i))continue;
        const candidates=Array.from(result,r=>r.transcript.trim());
        let found="",spoken=candidates[0]||"";
        for(const phrase of candidates){
          found=matchName(typed.current,phrase);
          if(found){spoken=phrase;break}
        }
        setHeard(spoken);
        if(!found)continue;
        s.seen.add(i);
        const a=audio.current;
        if(!s.owned&&!a.paused){
          s.owned=true;s.quiet=0;a.pause();setLeft(2);
          setMessage(found+" heard · music paused");log("Paused for "+found);
        }else if(!s.owned)setMessage(found+" heard · press Play to try with music");
      }
    };
    rec.onerror=e=>{
      if(!valid()||e.error==="no-speech")return;
      stop("Speech recognition stopped ("+e.error+"). Check microphone access, language and connection.");
    };
    rec.onend=()=>{
      if(!valid())return;
      if(++s.retries>5){stop("Recognition ended. Tap Start to reconnect.");return}
      s.rec=null;s.seen.clear();
      s.restart=setTimeout(()=>listen(s),350);
    };
    try{rec.start()}catch{stop("Recognition unavailable. Try desktop Chrome or Edge.")}
  }
  function edit(value,language=lang){
    typed.current=value;setName(value);setLang(language);setHeard("");
    const s=session.current;
    if(!s)return;
    s.lang=language;
    if(!s.owned)setMessage(parse(value).length?"Listening for "+value.trim():"Enter a name to match");
    if(!s.mic||!s.ctx||!s.ready)return;
    const old=s.rec;s.rec=null;clearTimeout(s.restart);
    try{old?.abort()}catch{}
    s.seen.clear();s.retries=0;
    s.restart=setTimeout(()=>listen(s),300);
  }
  async function start(){
    const API=window.SpeechRecognition||window.webkitSpeechRecognition;
    if(!API||!navigator.mediaDevices?.getUserMedia){
      setMessage("Recognition unavailable. Try desktop Chrome or Edge on HTTPS.");return
    }
    const a=audio.current;
    const s={API,lang,seen:new Set(),owned:false,retries:0,lastVoice:0,quiet:0};
    session.current=s;
    setState("starting");setMessage("Allow microphone access to begin");
    try{
      s.ctx=new AudioContext();
      const ready=s.ctx.resume();
      if(a.paused)a.play().catch(()=>{if(session.current===s)log("Press Play to start audio")});
      await ready;
      if(session.current!==s)return;
      const mic=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true,autoGainControl:true}});
      if(session.current!==s){mic.getTracks().forEach(t=>t.stop());return}
      s.mic=mic;
      mic.getAudioTracks()[0].onended=()=>{if(session.current===s)stop("Microphone disconnected")};
      const node=s.ctx.createAnalyser();node.fftSize=2048;
      s.ctx.createMediaStreamSource(mic).connect(node);
      const data=new Float32Array(node.fftSize);
      let drawn=0,last=0;
      function tick(now){
        if(session.current!==s)return;
        node.getFloatTimeDomainData(data);
        let total=0;
        for(const x of data)total+=x*x;
        if(now-drawn>60){
          setBars(Array.from({length:64},(_,i)=>{
            let peak=0;for(let j=i*32;j<i*32+32;j++)peak=Math.max(peak,Math.abs(data[j]));
            return Math.min(100,Math.max(3,peak*460))
          }));drawn=now;
        }
        if(s.owned){
          if(now-last>250||s.ctx.state!=="running"||mic.getAudioTracks()[0].muted||
             Math.sqrt(total/data.length)>.017||now-s.lastVoice<200)s.quiet=0;
          else if(!s.quiet)s.quiet=now;
          const remaining=s.quiet?Math.max(0,2-(now-s.quiet)/1000):2;
          setLeft(remaining);
          if(!remaining){
            s.owned=false;setLeft(null);setMessage("Listening for "+typed.current.trim());
            a.play().then(()=>log("Resumed after silence")).catch(()=>setMessage("Press Play to resume"));
          }
        }
        last=now;s.frame=requestAnimationFrame(tick);
      }
      s.ready=true;log("Microphone connected");listen(s);tick(performance.now());
    }catch(e){if(session.current===s)stop("Could not access microphone · "+e.name)}
  }
  function cancelResume(){
    if(session.current?.owned){session.current.owned=false;setLeft(null);setMessage("Listening · playback is yours")}
  }
  function toggle(){
    cancelResume();
    const a=audio.current;
    if(a.paused)a.play().catch(()=>setMessage("Cannot play this audio file"));
    else a.pause();
  }
  function changeTrack(e){
    const file=e.target.files?.[0];if(!file)return;
    cancelResume();audio.current.pause();URL.revokeObjectURL(url.current);
    url.current=URL.createObjectURL(file);audio.current.src=url.current;
    setTrack(file.name);setCurrent(0);setDuration(0);log("Selected local audio");
  }
  return <div className="engine live-engine">
    <div className="engine-header"><div className="engine-brand"><AudioLines size={21}/> AURIS LIVE ENGINE</div>
      <div className="engine-status">{state==="on"?"MIC ON":state==="off"?"MIC OFF":"CONNECTING"}</div></div>
    <div className="engine-content">
      <div className={"live-wave "+(left!==null?"name-found":"")} aria-hidden="true">{bars.map((h,i)=><span key={i} style={{height:h+"%"}}/>)}</div>
      <div className="engine-message"><strong role="status">{message}</strong>
        <small>{left!==null?"Quiet time remaining · "+left.toFixed(1)+"s":heard?"Heard: "+heard:"Wear headphones for best results"}</small>
      </div>
      <label htmlFor="live-name">NAME OR NICKNAMES · SEPARATE WITH COMMAS</label>
      <input id="live-name" placeholder="e.g. Oishi, Gungun, Chini" value={name} maxLength={150}
        onChange={e=>edit(e.target.value)} onKeyDown={e=>{if(e.key==="Enter"&&!session.current&&parse(name).length)start()}}/>
      <div style={{display:"flex",alignItems:"center",justifyContent:"space-between",marginTop:12,fontSize:13}}>
        <span>Spoken language</span><select aria-label="Spoken language" value={lang} onChange={e=>edit(name,e.target.value)}
          style={{background:"#20271a",color:"#d7fa76",border:"1px solid #485439",padding:7,borderRadius:5}}>
          <option value="en-IN">English (India)</option><option value="bn-IN">বাংলা (ভারত)</option>
          <option value="bn-BD">বাংলা (বাংলাদেশ)</option><option value="hi-IN">हिन्दी</option>
          <option value="en-US">English (US)</option><option value="en-GB">English (UK)</option>
        </select>
      </div>
      <p className="live-disclaimer">Your browser may send speech to its recognition provider. Selected music stays in this browser. Only this player is controlled.</p>
      <button className={"live-mic "+(state!=="off"?"mic-active":"")} disabled={state==="off"&&!parse(name).length}
        onClick={()=>session.current?stop():start()}>{state==="off"?<><Mic size={18}/> Start listening &amp; play</>:<><MicOff size={18}/> Turn microphone off</>}</button>
      {left!==null&&<button className="live-mic mic-active" onClick={cancelResume}>Keep paused</button>}
      <div className="live-player"><div className="live-track-row"><div className="album-art"><Music/></div>
        <div className="live-track-info"><strong>{track}</strong><small>{left!==null?"Paused by AURIS":playing?"Playing":"Paused"}</small></div>
        <button className="live-play" onClick={toggle} aria-label={playing?"Pause music":"Play music"}>{playing?<Pause/>:<Play/>}</button></div>
        <input className="audio-range" aria-label="Playback position" type="range" min="0" max={duration||1} value={Math.min(current,duration||1)} step=".1" onChange={e=>{if(duration)audio.current.currentTime=+e.target.value}}/>
        <div className="audio-times"><span>{time(current)}</span><span>{time(duration)}</span></div>
        <div className="volume-row"><Volume2 size={18}/><input aria-label="Volume" type="range" min="0" max="1" step=".01" value={volume} onChange={e=>{audio.current.volume=+e.target.value;setVolume(+e.target.value)}}/></div>
        <audio ref={audio} loop onPlay={()=>setPlaying(true)} onPause={()=>setPlaying(false)} onTimeUpdate={e=>setCurrent(e.target.currentTime)}
          onLoadedMetadata={e=>setDuration(Number.isFinite(e.target.duration)?e.target.duration:0)}/>
      </div>
      <label className="upload-music"><Upload size={17}/>Try your own music<input type="file" accept="audio/*" onChange={changeTrack}/></label>
      <div className="live-activity"><div className="activity-title">LIVE ACTIVITY</div>{logs.map((l,i)=><div key={i} className="activity-row"><span className="activity-dot"/>{l.msg}<time>{l.at}</time></div>)}</div>
    </div>
  </div>
}

function createDemoTrack() {
  const rate = 22050;
  const duration = 48;
  const length = rate * duration;
  const buffer = new ArrayBuffer(44 + length * 2);
  const view = new DataView(buffer);

  function text(offset, value) {
    for (let i = 0; i < value.length; i++)
      view.setUint8(offset + i, value.charCodeAt(i));
  }

  text(0, "RIFF");
  view.setUint32(4, 36 + length * 2, true);
  text(8, "WAVE");
  text(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, rate, true);
  view.setUint32(28, rate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  text(36, "data");
  view.setUint32(40, length * 2, true);

  const chords = [
    [130.81, 164.81, 196, 246.94],
    [110, 130.81, 164.81, 196],
    [87.31, 130.81, 174.61, 220],
    [98, 146.83, 196, 246.94]
  ];

  for (let i = 0; i < length; i++) {
    const t = i / rate;
    const chord = chords[Math.floor(t / 4) % 4];
    const beat = t % 0.5;
    const note = chord[Math.floor(t / 0.5) % 4] * 2;
    const pad = chord.reduce((sum, f) =>
      sum + Math.sin(2 * Math.PI * f * t) * 0.035, 0);
    const melody = Math.sin(2 * Math.PI * note * t)
      * Math.exp(-beat * 7) * 0.12;
    const bass = Math.sin(2 * Math.PI * chord[0] / 2 * t) * 0.07;
    const kick = Math.sin(2 * Math.PI * (48 * beat + 3 * (1 - Math.exp(-beat * 20))))
      * Math.exp(-beat * 25) * 0.09;
    const fade = Math.min(1, t / 2, (duration - t) / 2);
    const sample = Math.max(-1, Math.min(1, (pad + melody + bass + kick) * fade));
    view.setInt16(44 + i * 2, sample * 32767, true);
  }

  return URL.createObjectURL(new Blob([buffer], { type: "audio/wav" }));
}
