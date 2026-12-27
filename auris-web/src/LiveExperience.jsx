import { useState, useRef, useEffect } from "react";
import {
  AudioLines, Mic, MicOff, Play, Pause,
  Upload, Volume2, Lock, Music
} from "lucide-react";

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

export default function LiveExperience() {
  const [name, setName] = useState("");
  const [enabled, setEnabled] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [detected, setDetected] = useState(false);
  const [status, setStatus] = useState("Ready when you are.");
  const [heard, setHeard] = useState("");
  const [track, setTrack] = useState("Beyond Listening");
  const [src, setSrc] = useState("");
  const [volume, setVolume] = useState(0.45);
  const [current, setCurrent] = useState(0);
  const [duration, setDuration] = useState(0);
  const [bars, setBars] = useState(Array(64).fill(3));
  const [logs, setLogs] = useState([]);
  const [remaining, setRemaining] = useState(2);

  const audio = useRef(null);
  const recognition = useRef(null);
  const stream = useRef(null);
  const context = useRef(null);
  const analyser = useRef(null);
  const frame = useRef(null);
  const active = useRef(false);
  const starting = useRef(false);
  const generation = useRef(0);
  const pausedByName = useRef(false);
  const quietSince = useRef(0);
  const lastSpeech = useRef(0);
  const nameRef = useRef("");
  const objectUrl = useRef("");
  const restart = useRef(null);
  const lastDraw = useRef(0);
  const noiseFloor = useRef(0.006);

  nameRef.current = name;

  function log(message) {
    setLogs(old => [{
      time: new Date().toLocaleTimeString(),
      message
    }, ...old].slice(0, 6));
  }

  useEffect(() => {
    const url = createDemoTrack();
    objectUrl.current = url;
    setSrc(url);

    return () => {
      active.current = false;
      generation.current++;
      clearTimeout(restart.current);
      cancelAnimationFrame(frame.current);
      try { recognition.current?.abort(); } catch {}
      stream.current?.getTracks().forEach(t => t.stop());
      context.current?.close().catch(() => {});
      URL.revokeObjectURL(objectUrl.current);
    };
  }, []);

  useEffect(() => {
    if (audio.current) audio.current.volume = volume;
  }, [volume]);

  function stopListening() {
    generation.current++;
    starting.current = false;
    active.current = false;
    clearTimeout(restart.current);
    cancelAnimationFrame(frame.current);
    try { recognition.current?.abort(); } catch {}
    recognition.current = null;
    stream.current?.getTracks().forEach(t => t.stop());
    stream.current = null;
    context.current?.close().catch(() => {});
    context.current = null;
    analyser.current = null;
    pausedByName.current = false;
    setEnabled(false);
    setDetected(false);
    setBars(Array(64).fill(3));
    setStatus("Microphone disabled.");
    log("Microphone disconnected");
  }

  function monitor() {
    if (!active.current || !analyser.current) return;

    const node = analyser.current;
    const data = new Float32Array(node.fftSize);
    node.getFloatTimeDomainData(data);

    let sum = 0;
    for (const sample of data) sum += sample * sample;
    const rms = Math.sqrt(sum / data.length);
    const now = performance.now();

    if (!pausedByName.current && rms < 0.02)
      noiseFloor.current = noiseFloor.current * 0.98 + rms * 0.02;

    const threshold = Math.max(0.012, noiseFloor.current * 3);

    if (now - lastDraw.current > 55) {
      const values = Array.from({ length: 64 }, (_, i) => {
        const start = Math.floor(i * data.length / 64);
        const end = Math.floor((i + 1) * data.length / 64);
        let peak = 0;
        for (let j = start; j < end; j++)
          peak = Math.max(peak, Math.abs(data[j]));
        return Math.max(3, Math.min(100, peak * 450));
      });
      setBars(values);
      lastDraw.current = now;
    }

    if (pausedByName.current) {
      if (rms > threshold || now - lastSpeech.current < 250) {
        quietSince.current = 0;
        setRemaining(2);
      } else {
        if (!quietSince.current) quietSince.current = now;

        const left = Math.max(0, 2 - (now - quietSince.current) / 1000);
        setRemaining(left);

        if (left === 0) {
          pausedByName.current = false;
          setDetected(false);
          setStatus("Listening again.");
          audio.current?.play().then(() => {
            log("Silence detected - music resumed");
          }).catch(() => {
            setStatus("Press Play to resume music.");
            log("Automatic playback blocked by browser");
          });
        }
      }
    }

    frame.current = requestAnimationFrame(monitor);
  }

  async function startListening() {
    if (!nameRef.current.trim()) {
      setStatus("Enter your name first.");
      return;
    }

    if (starting.current || active.current) return;

    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRecognition) {
      setStatus("Speech recognition unavailable. Try desktop Chrome or Edge.");
      return;
    }

    if (!navigator.mediaDevices?.getUserMedia) {
      setStatus("Microphone access requires HTTPS or localhost.");
      return;
    }

    starting.current = true;
    const session = ++generation.current;
    setStatus("Requesting microphone permission...");

    try {
      const mic = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true
        }
      });

      if (session !== generation.current) {
        mic.getTracks().forEach(t => t.stop());
        return;
      }

      stream.current = mic;

      const AudioContext = window.AudioContext || window.webkitAudioContext;
      const ctx = new AudioContext();
      context.current = ctx;
      await ctx.resume();

      if (session !== generation.current) return;

      const node = ctx.createAnalyser();
      node.fftSize = 2048;
      ctx.createMediaStreamSource(mic).connect(node);
      analyser.current = node;

      const rec = new SpeechRecognition();
      recognition.current = rec;
      rec.continuous = true;
      rec.interimResults = true;
      rec.lang = "en-IN";

      rec.onresult = event => {
        if (!active.current || session !== generation.current) return;

        const spoken = Array.from(event.results)
          .slice(event.resultIndex)
          .map(r => r[0].transcript)
          .join(" ");

        setHeard(spoken);
        lastSpeech.current = performance.now();

        const normalize = value => value
          .toLowerCase()
          .normalize("NFKC")
          .replace(/[^\p{L}\p{N}]+/gu, " ")
          .trim();

        const target = normalize(nameRef.current);
        const phrase = normalize(spoken);
        const match = target &&
          (" " + phrase + " ").includes(" " + target + " ");

        if (match && !pausedByName.current && audio.current && !audio.current.paused) {
          pausedByName.current = true;
          quietSince.current = 0;
          audio.current.pause();
          setDetected(true);
          setRemaining(2);
          setStatus(nameRef.current + " detected!");
          log("Name detected - music paused");
        }
      };

      rec.onerror = event => {
        if (session !== generation.current) return;
        if (event.error === "aborted" || event.error === "no-speech") return;
        stopListening();
        setStatus("Recognition error: " + event.error);
      };

      rec.onend = () => {
        if (!active.current || session !== generation.current) return;
        restart.current = setTimeout(() => {
          if (active.current && session === generation.current) {
            try { rec.start(); }
            catch {
              stopListening();
              setStatus("Recognition stopped. Enable the microphone again.");
            }
          }
        }, 350);
      };

      active.current = true;
      rec.start();
      setEnabled(true);
      setStatus("Listening for " + nameRef.current + ".");
      log("Microphone connected");
      monitor();

    } catch (error) {
      if (session !== generation.current) return;
      stopListening();
      setStatus("Could not start microphone: " + error.message);
    } finally {
      if (session === generation.current) starting.current = false;
    }
  }

  async function toggleMusic() {
    if (!audio.current) return;

    if (pausedByName.current) {
      pausedByName.current = false;
      setDetected(false);
      setStatus(enabled ? "Listening again." : "Microphone disabled.");
      return;
    }

    if (audio.current.paused) {
      try {
        await audio.current.play();
        log("Music playing");
      } catch {
        setStatus("Unable to play this audio file.");
      }
    } else {
      audio.current.pause();
      log("Music paused manually");
    }
  }

  function uploadMusic(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    audio.current?.pause();
    pausedByName.current = false;
    setDetected(false);
    URL.revokeObjectURL(objectUrl.current);
    const url = URL.createObjectURL(file);
    objectUrl.current = url;
    setSrc(url);
    setTrack(file.name.replace(/\.[^.]+$/, ""));
    setCurrent(0);
    setDuration(0);
    log("Personal audio file loaded");
  }

  function formatTime(seconds) {
    if (!Number.isFinite(seconds)) return "0:00";
    return Math.floor(seconds / 60) + ":" +
      String(Math.floor(seconds % 60)).padStart(2, "0");
  }

  return (
    <div className="engine live-engine">
      <div className="engine-header">
        <div className="engine-brand">
          <AudioLines size={21}/> AURIS LIVE ENGINE
        </div>
        <div className="window-dots"><i/><i/><i/></div>
      </div>

      <div className="engine-content">
        <div className="engine-status">
          <span className={"status-dot " + (enabled ? "green" : "")}/>
          {enabled ? "LIVE RECOGNITION" : "MICROPHONE OFF"}
          <span className="engine-version">V.02</span>
        </div>

        <div className={"live-wave " + (detected ? "name-found" : "")}>
          {bars.map((height, i) =>
            <span key={i} style={{height: height + "%"}}/>
          )}
        </div>

        <div className="engine-message" aria-live="polite">
          <strong>{status}</strong>
          <small>
            {detected
              ? "Waiting for silence - " + remaining.toFixed(1) + "s"
              : heard ? 'Heard: "' + heard + '"' : "Real browser-based recognition"}
          </small>
        </div>

        <label htmlFor="live-name">YOUR NAME</label>
        <input id="live-name" placeholder="Enter your name"
          value={name} maxLength={40}
          disabled={enabled}
          onChange={e => setName(e.target.value)}/>

        <button
          className={"live-mic " + (enabled ? "mic-active" : "")}
          onClick={enabled ? stopListening : startListening}>
          {enabled ? <MicOff size={19}/> : <Mic size={19}/>}
          {enabled ? "Disable microphone" : "Enable live recognition"}
        </button>

        <div className="live-player">
          <div className="live-track-row">
            <div className="album-art"><Music size={27}/></div>
            <div className="live-track-info">
              <strong>{track}</strong>
              <small>{detected ? "Paused by AURIS" : "Audio demonstration"}</small>
            </div>
            <button className="live-play" onClick={toggleMusic}
              aria-label={playing ? "Pause music" : "Play music"}>
              {playing ? <Pause/> : <Play/>}
            </button>
          </div>

          <input type="range" className="audio-range"
            min="0" max={duration || 1} step="0.1"
            value={Math.min(current, duration || 1)}
            aria-label="Playback position"
            onChange={e => {
              if (audio.current && duration)
                audio.current.currentTime = Number(e.target.value);
            }}/>

          <div className="audio-times">
            <span>{formatTime(current)}</span>
            <span>{formatTime(duration)}</span>
          </div>

          <div className="volume-row">
            <Volume2 size={17}/>
            <input type="range" min="0" max="1" step="0.01"
              value={volume} aria-label="Volume"
              onChange={e => setVolume(Number(e.target.value))}/>
          </div>

          <audio ref={audio} src={src} loop preload="metadata"
            onPlay={() => setPlaying(true)}
            onPause={() => setPlaying(false)}
            onTimeUpdate={e => setCurrent(e.currentTarget.currentTime)}
            onLoadedMetadata={e => setDuration(e.currentTarget.duration)}/>
        </div>

        <label className="upload-music">
          <Upload size={17}/> Try with your own music
          <input type="file" accept="audio/*" onChange={uploadMusic}/>
        </label>

        <div className="live-activity">
          <div className="activity-title">LIVE ACTIVITY</div>
          {logs.length === 0 &&
            <small>Your recognition events will appear here.</small>}
          {logs.map((item, i) => (
            <div className="activity-row" key={i}>
              <span className="activity-dot"/>
              <span>{item.message}</span>
              <time>{item.time}</time>
            </div>
          ))}
        </div>

        <p className="live-disclaimer">
          Use headphones for best results. Browser speech recognition
          may send speech to your browser provider for processing.
          Uploaded music stays in this browser.
        </p>
      </div>

      <div className="engine-footer">
        <Lock size={12}/> BROWSER DEMONSTRATION
        <span>LIVE AUDIO</span>
      </div>
    </div>
  );
}
