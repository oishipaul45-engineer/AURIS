<div align="center">

<img src="./assets/auris-banner.svg" width="100%" alt="AURIS — Beyond Listening"/>

<br/>

### Your music. Your surroundings. One seamless experience.

[![EXPERIENCE AURIS LIVE](https://img.shields.io/badge/EXPERIENCE_AURIS_LIVE-d7fa76?style=for-the-badge&logo=googlechrome&logoColor=10110f)](https://auris-ly28.onrender.com/)

An intelligent audio-awareness system that recognises when someone calls your name and makes room for the world around you.

[Explore the experience](#-experience-auris) · [Architecture](#-under-the-surface) · [Get started](#-get-started) · [Roadmap](#-the-road-ahead)

![Platform](https://img.shields.io/badge/PLATFORM-WINDOWS-d7fa76?style=flat-square&labelColor=10110f)
![Engine](https://img.shields.io/badge/ENGINE-SHERPA--ONNX-d7fa76?style=flat-square&labelColor=10110f)
![Frontend](https://img.shields.io/badge/FRONTEND-REACT-d7fa76?style=flat-square&labelColor=10110f)
![Status](https://img.shields.io/badge/STATUS-IN_DEVELOPMENT-d7fa76?style=flat-square&labelColor=10110f)

</div>

---

## 01 — The idea

Music should bring you closer to life. Not further from it.

Headphones create a personal space. But sometimes that space makes us miss the people around us.

**AURIS bridges that gap.**

It is designed to recognise your configured name, pause supported media playback and resume listening after a quiet interval — without requiring you to reach for your device.

<div align="center">
<img src="./assets/auris-experience.svg" width="100%" alt="Listen, recognise, respond and resume"/>
</div>

## 02 — Experience AURIS

AURIS offers two distinct experiences.

<table>
<tr>
<td width="50%" valign="top">

### Desktop application

**The native experience.**

- Local keyword recognition
- Windows media integration
- Configurable name profile
- Floating microphone control
- System tray integration
- Automatic pause and resume

</td>
<td width="50%" valign="top">

### Interactive web experience

**Try it before installing.**

- Real microphone recognition
- Built-in instrumental soundtrack
- Personal audio file playback
- Live microphone waveform
- Recognition activity history
- Automatic playback recovery

</td>
</tr>
</table>

### Try the live demonstration

1. Open the AURIS website.
2. Navigate to **Meet the moment**.
3. Enter your name.
4. Enable microphone recognition.
5. Play the demo soundtrack or select your own audio.
6. Ask someone to call your name.
7. Observe playback pause and resume after detected silence.

Headphones are recommended for the best experience.

**[Experience AURIS live](https://auris-ly28.onrender.com/)** — no installation required.

## 03 — Under the surface

<div align="center">
<img src="./assets/auris-architecture.svg" width="100%" alt="Conceptual AURIS architecture"/>
</div>

The desktop and browser implementations share the same interaction concept but use different recognition technologies.

| Layer | Desktop | Browser |
|:---|:---|:---|
| Audio input | Microphone / SoundDevice | MediaDevices |
| Recognition | Sherpa-ONNX | Web Speech API |
| Audio analysis | Python / NumPy | Web Audio API |
| Media control | Supported Windows media sessions | HTML Audio |
| Interface | PySide6 | React |
| Configuration | Local name profile | User-entered name |

### Technology

<div align="center">

<img src="https://skillicons.dev/icons?i=python,js,react,vite,html,css,git,github,vscode&amp;theme=dark" alt="Technology stack"/>

</div>

**Desktop:** Python, PySide6, Sherpa-ONNX, NumPy, SoundDevice, SentencePiece, Windows media integration.

**Web:** React, Vite, JavaScript, CSS, Framer Motion, Web Audio API, Web Speech API.

**Packaging:** PyInstaller and Inno Setup.

## 04 — Get started

### Clone the repository

```bash
git clone https://github.com/oishipaul45-engineer/AURIS.git
cd AURIS
```

### Run the website locally

Requirements: Node.js compatible with the project's Vite version, npm and a supported browser.

```bash
cd auris-web
npm ci
npm run dev
```

Open the local address displayed in the terminal.

Chrome or Edge is recommended for testing browser speech recognition. Microphone access requires localhost or HTTPS.

### Windows desktop application

The Windows application is currently undergoing release preparation.

The source code is available in the repository, including the microphone interface, listener and setup scripts. Desktop setup requires Python dependencies and the compatible Sherpa-ONNX recognition model.

The packaged installer will be published through GitHub Releases after security review and installer testing.

[View releases](https://github.com/oishipaul45-engineer/AURIS/releases)

## 05 — Privacy by design

The native desktop recognition engine is designed to process keyword recognition locally.

The browser demonstration uses browser-provided speech recognition, which may require an internet connection and may send speech to the browser provider for processing.

Personal audio files selected in the demonstration are played locally in the browser.

Recognition can be disabled through the microphone control.

## 06 — Project structure

```text
AURIS/
├── assets/             Documentation and visual identity
├── MicButton/          Floating microphone application
├── QuickToggle/        Earlier microphone control implementation
├── auris-web/          React website and live demonstration
│   ├── public/
│   └── src/
│       ├── App.jsx
│       ├── App.css
│       └── LiveExperience.jsx
├── auris.py            Experimental audio engine
├── auris_media.py      Media integration
├── auris_learn.py      Name-training experiments
├── auris_calls.py      Recognition experiments
├── auris_focus.py      Focus mode experiments
└── README.md
```

## 07 — The road ahead

- [x] Desktop audio-awareness prototype
- [x] Configurable name recognition
- [x] Floating microphone interface
- [x] Interactive product website
- [x] Live browser demonstration
- [x] Personal audio playback
- [x] Public website deployment
- [ ] Windows installer verification and release
- [ ] Expanded recognition testing
- [ ] Android application
- [ ] iOS feasibility evaluation

## 08 — Community

Feedback, bug reports and feature suggestions are welcome.

[Report an issue](https://github.com/oishipaul45-engineer/AURIS/issues/new) · [Browse the source](https://github.com/oishipaul45-engineer/AURIS)

Please avoid including private recordings, credentials or personal information in issue reports.

The repository's software licensing terms are pending selection. Public source availability does not itself grant unrestricted redistribution rights.

## 09 — Credits

AURIS uses open-source technologies including Sherpa-ONNX, PySide6, React and Vite. Third-party components retain their respective licenses.

Website photography credits are documented in [PHOTOGRAPHY.md](./auris-web/PHOTOGRAPHY.md).

---

<div align="center">

### Designed & developed by Oishi Paul

[GitHub](https://github.com/oishipaul45-engineer) · [LinkedIn](https://www.linkedin.com/in/oishi-paul-328a37399/) · [Portfolio](https://oishi-portfolio.onrender.com/)

<br/>

**A U R I S .**

*Designed for the moments that matter.*

<sub>2026 · BEYOND LISTENING</sub>

</div>

