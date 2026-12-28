import LiveExperience from "./LiveExperience";
import React, { useState, useEffect, useRef } from "react";
import { motion, useScroll, useSpring } from "framer-motion";
import {
  AudioLines, ArrowUpRight, ArrowDown, ArrowRight,
  Mic, MicOff, Play, Pause, ShieldCheck, Monitor,
  Smartphone, Apple, Menu, X, Check, Code2,
  Volume2, Radio, Headphones, Lock, Zap
} from "lucide-react";
import "./App.css";

function Reveal({ children, className = "" }) {
  return (
    <motion.div
      className={className}
      initial={{ opacity: 0, y: 28 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, amount: 0.12 }}
      transition={{ duration: 0.7, ease: [0.22, 1, 0.36, 1] }}
    >
      {children}
    </motion.div>
  );
}

function Wave({ active = true, detected = false, count = 85 }) {
  return (
    <div className={`waveform ${active ? "active" : ""} ${detected ? "detected" : ""}`} aria-hidden="true">
      {Array.from({ length: count }, (_, i) => (
        <span key={i} style={{
          "--height": `${8 + Math.abs(Math.sin(i * .61) * Math.cos(i * .17)) * 88}%`,
          "--delay": `${i * -.035}s`,
          "--speed": `${.7 + (i % 7) * .13}s`
        }}/>
      ))}
    </div>
  );
}

function Experience() {
  const [name, setName] = useState("");
  const [enabled, setEnabled] = useState(true);
  const [phase, setPhase] = useState("listening");
  const [remaining, setRemaining] = useState(2);
  const timer = useRef(null);
  const interval = useRef(null);

  function clearTimers() {
    clearTimeout(timer.current);
    clearInterval(interval.current);
  }

  useEffect(() => () => clearTimers(), []);

  function trigger() {
    if (!enabled || !name.trim()) return;
    clearTimers();
    setPhase("detected");
    setRemaining(2);

    const start = Date.now();
    interval.current = setInterval(() => {
      setRemaining(Math.max(0, 2 - (Date.now() - start) / 1000));
    }, 40);

    timer.current = setTimeout(() => {
      clearInterval(interval.current);
      setPhase("resumed");
      setRemaining(0);
    }, 2000);
  }

  function toggle() {
    clearTimers();
    setEnabled(!enabled);
    setPhase("listening");
  }

  const paused = phase === "detected";

  return (
    <div className="engine">
      <div className="engine-header">
        <div className="engine-brand"><AudioLines size={21}/> AURIS ENGINE</div>
        <div className="window-dots"><i/><i/><i/></div>
      </div>

      <div className="engine-content">
        <div className="engine-status">
          <span className={`status-dot ${enabled ? "green" : ""}`}/>
          {enabled ? "SYSTEM ACTIVE" : "SYSTEM OFFLINE"}
          <span className="engine-version">V.01</span>
        </div>

        <Wave active={enabled && !paused} detected={paused}/>

        <div className="engine-message" aria-live="polite">
          <strong>
            {!enabled ? "Microphone off" :
             paused ? `${name} detected.` :
             phase === "resumed" ? "Back to your music." :
             "Listening for you."}
          </strong>
          <small>
            {paused ? "Media paused automatically" :
             enabled ? "Name recognition simulation" : "Recognition disabled"}
          </small>
        </div>

        <label htmlFor="demo-name">CONFIGURE YOUR NAME</label>
        <input id="demo-name" placeholder="Enter your name" value={name}
          maxLength={40} onChange={e => setName(e.target.value)}/>

        <div className="engine-actions">
          <button className={`mic-toggle ${enabled ? "enabled" : ""}`} onClick={toggle}>
            {enabled ? <Mic size={18}/> : <MicOff size={18}/>}
            {enabled ? "ON" : "OFF"}
          </button>
          <button className="button lime" disabled={!enabled || !name.trim()} onClick={trigger}>
            Simulate name call <ArrowRight size={17}/>
          </button>
        </div>

        <div className="media-player">
          <div className="playback-icon">
            {paused ? <Pause size={23}/> : <Play size={23}/>}
          </div>
          <div className="media-info">
            <strong>{paused ? "Playback paused" : "Playback active"}</strong>
            <small>{paused ? `Resuming in ${remaining.toFixed(1)}s` : "Simulated media session"}</small>
            <div className="track">
              <div style={{ width: paused ? `${remaining / 2 * 100}%` : "100%" }}/>
            </div>
          </div>
          <Volume2 size={20}/>
        </div>
      </div>

      <div className="engine-footer">
        <Lock size={12}/> LOCAL PROCESSING
        <span>INTERACTIVE SIMULATION</span>
      </div>
    </div>
  );
}

export default function App() {
  const [menu, setMenu] = useState(false);
  const [installPrompt, setInstallPrompt] = useState(null);
  const [installOpen, setInstallOpen] = useState(false);
  const [isInstalled, setIsInstalled] = useState(false);

  useEffect(() => {
    const standalone = window.matchMedia("(display-mode: standalone)").matches
      || window.navigator.standalone === true;
    setIsInstalled(standalone);

    const handlePrompt = (event) => {
      event.preventDefault();
      setInstallPrompt(event);
    };
    const handleInstalled = () => {
      setIsInstalled(true);
      setInstallPrompt(null);
      setInstallOpen(false);
    };

    window.addEventListener("beforeinstallprompt", handlePrompt);
    window.addEventListener("appinstalled", handleInstalled);
    return () => {
      window.removeEventListener("beforeinstallprompt", handlePrompt);
      window.removeEventListener("appinstalled", handleInstalled);
    };
  }, []);

  const handleInstall = async () => {
    if (installPrompt) {
      await installPrompt.prompt();
      const choice = await installPrompt.userChoice;
      if (choice.outcome === "accepted") setInstallOpen(false);
      setInstallPrompt(null);
    } else {
      setInstallOpen(true);
    }
  };

  const isIOS = /iphone|ipad|ipod/i.test(navigator.userAgent)
    || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const { scrollYProgress } = useScroll();
  const progress = useSpring(scrollYProgress, { stiffness: 120, damping: 25 });

  const steps = [
    ["01", Headphones, "Get lost in the music.", "Listen to your favourite playlist, podcast or video as you normally would."],
    ["02", Radio, "Someone calls your name.", "AURIS monitors for your configured name through its local recognition engine."],
    ["03", Pause, "The music makes room.", "Supported media playback pauses automatically, allowing you to respond."],
    ["04", Play, "Back to your world.", "Playback resumes after the quiet interval, without reaching for your device."]
  ];

  return (
    <div className="site">
      <motion.div className="scroll-progress" style={{ scaleX: progress }}/>

      <header className="navigation">
        <a className="wordmark" href="#">
          <AudioLines size={27}/> AURIS<span>.</span>
        </a>

        <button className="mobile-menu" onClick={() => setMenu(!menu)} aria-label="Toggle menu">
          {menu ? <X/> : <Menu/>}
        </button>

        <nav className={menu ? "nav-links open" : "nav-links"}>
          <a href="#how" onClick={() => setMenu(false)}>How it works</a>
          <a href="#experience" onClick={() => setMenu(false)}>Experience</a>
          <a href="#technology" onClick={() => setMenu(false)}>Technology</a>
        </nav>

        <button type="button" className="nav-download" onClick={handleInstall}>{isInstalled ? "AURIS Installed" : "Install AURIS"} <ArrowUpRight size={17}/></button>
      </header>

      <main>
        <section className="hero">
          <div className="hero-top">
            <span><i/> AUDIO AWARENESS SOFTWARE</span>
            <span>INDEPENDENTLY DEVELOPED / 2026</span>
          </div>

          <motion.div className="hero-heading"
            initial={{ opacity: 0, y: 45 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 1, ease: [0.22, 1, 0.36, 1] }}>
            <h1>Beyond<br/><em>listening.</em></h1>
            <div className="hero-side">
              
              <p>Your music. Your surroundings.<br/>One seamless experience.</p>
              <a className="button lime" href="#experience">Experience AURIS <ArrowUpRight size={18}/></a>
            </div>
          </motion.div>

          <div className="hero-signal">
            <div className="signal-meta">
              <span><i/> SIGNAL MONITOR</span>
              <span>OFFLINE KEYWORD RECOGNITION</span>
            </div>
            <Wave count={110}/>
            <div className="signal-center">
              <span className="signal-marker"/>
              <div className="signal-tag">NAME DETECTED</div>
            </div>
            <div className="signal-bottom">
              <span>01 — LISTEN</span>
              <span>02 — RECOGNISE</span>
              <span>03 — RESPOND</span>
            </div>
          </div>

          <div className="hero-bottom">
            <p>Never miss the moment someone needs you.</p>
            <a href="#how"><ArrowDown size={17}/> SCROLL TO DISCOVER</a>
          </div>
        </section>

        <section className="manifesto" id="how">
          <Reveal>
            <div className="section-index">01 / THE IDEA</div>
            <h2>Music should bring you<br className="desktop-break"/> closer to life.<br/><em>Not further from it.</em></h2>
            <p>AURIS is a desktop audio-awareness application that recognises when someone calls your name and intelligently manages supported media playback.</p>
          </Reveal>
        </section>

        <section className="story">
          <div className="story-title">
            <span>THE AURIS EXPERIENCE</span>
            <span>FOUR SIMPLE MOMENTS</span>
          </div>
          {steps.map(([number, Icon, title, description]) => (
            <Reveal className="story-row" key={number}>
              <span className="step-number">{number}</span>
              <div className="step-icon"><Icon size={35} strokeWidth={1.3}/></div>
              <h3>{title}</h3>
              <p>{description}</p>
              <ArrowUpRight className="step-arrow" size={22}/>
            </Reveal>
          ))}
        </section>

        <section className="experience" id="experience">
          <Reveal className="experience-copy">
            <div className="section-index">02 / TRY IT YOURSELF</div>
            <h2>Meet the<br/>moment.</h2>
            <p>Enter your name, put on your headphones and play a song. Ask someone to call your name aloud. Experience AURIS in action.</p>
            <div className="experience-note">
              <span className="status-dot green"/>
              REAL-TIME MICROPHONE RECOGNITION
            </div>
            <small>Enable your microphone to try live recognition. This demonstration controls music played on this website. The desktop edition uses a separate offline recognition engine.</small>
          </Reveal>
          <Reveal><LiveExperience/></Reveal>
        </section>

        <section className="technology" id="technology">
          <Reveal>
            <div className="section-index">03 / UNDER THE SURFACE</div>
            <h2>Quietly intelligent.</h2>
            <p>Designed around awareness, simplicity and privacy.</p>
          </Reveal>

          <div className="tech-grid">
            <Reveal className="tech-card tech-large">
              <div className="card-label">01 / RECOGNITION <Radio size={20}/></div>
              <div className="tech-wave"><Wave count={48}/></div>
              <h3>It listens for<br/>your name.</h3>
              <p>Local keyword spotting powered by Sherpa-ONNX.</p>
            </Reveal>

            <Reveal className="tech-card tech-privacy">
              <div className="card-label">02 / PRIVACY <Lock size={20}/></div>
              <div className="privacy-symbol"><ShieldCheck size={100} strokeWidth={.7}/></div>
              <h3>On-device.<br/>By design.</h3>
              <p>Recognition happens locally without cloud audio processing.</p>
            </Reveal>

            <Reveal className="tech-card tech-time">
              <div className="card-label">03 / RECOVERY <Zap size={20}/></div>
              <div className="big-number">02<span>s</span></div>
              <h3>Return to the rhythm.</h3>
              <p>Automatic playback recovery after the quiet interval.</p>
            </Reveal>

            <Reveal className="tech-card tech-control">
              <div className="card-label">04 / CONTROL <Mic size={20}/></div>
              <div className="desktop-preview">
                <div className="desktop-window"><AudioLines size={42}/></div>
                <div className="desktop-taskbar">
                  <div className="task-icons"><Monitor size={15}/><span/><span/></div>
                  <div className="auris-pill"><Mic size={15}/> AURIS <b>ON</b></div>
                </div>
              </div>
              <h3>Always your choice.</h3>
              <p>Enable or disable recognition with the desktop microphone control.</p>
            </Reveal>
          </div>
        </section>

        <section className="download" id="download">
          <Reveal>
            <div className="section-index">04 / AVAILABILITY</div>
            <h2>Make room<br/>for the world<span>.</span></h2>
            <p>A new way to experience everyday listening.</p>
          </Reveal>

          <div className="platform-list">
            {[
              [Monitor, "Windows", "Desktop / Version 1.0", "Security review pending"],
              [Smartphone, "Android", "Mobile / Planned", "In roadmap"],
              [Apple, "iOS", "Mobile / Feasibility", "Under consideration"]
            ].map(([Icon, title, subtitle, status]) => (
              <div className="platform-row" key={title}>
                <Icon size={29} strokeWidth={1.5}/>
                <div><h3>{title}</h3><small>{subtitle}</small></div>
                <span className="platform-status">{status}</span>
              </div>
            ))}
          </div>

          <p className="release-note">Windows public downloads are pending security verification and installer testing.</p>
        </section>
      </main>

      <footer>
        <div className="footer-main">
          <div className="footer-wordmark">AURIS<span>.</span></div>
          <p>Designed for the moments<br/>that matter.</p>
        </div>
        <div className="footer-bottom">
          <span>DESIGNED & DEVELOPED BY OISHI PAUL</span>
          <a href="https://github.com/oishipaul45-engineer" target="_blank" rel="noreferrer"><Code2 size={17}/> GITHUB <ArrowUpRight size={14}/></a>
          <span>2026 / AURIS</span>
        </div>
      </footer>
    </div>
  );
}


