"""Microphone and Windows media worker. The tray UI owns this child process."""

from pathlib import Path
import sys, json, time, asyncio, threading, re, os

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
HERE = Path(__file__).resolve().parent
os.chdir(HERE)
d = Path("sherpa-onnx-streaming-zipformer-en-2023-06-26")
stop = threading.Event()


def tell(mode, msg, **fields):
    print(json.dumps(dict(mode=mode, msg=msg, **fields)), flush=True)


def spellings(name, sound):
    import unicodedata
    def clean(text):
        ascii_text = unicodedata.normalize("NFKD",text).encode("ascii","ignore").decode()
        return " ".join(re.sub("[^A-Z ]"," ",ascii_text.upper()).split())
    base = clean(name)
    compact=base.replace(" ","")
    variants={
        "GUNGUN":["GUN GUN","GOON GOON","GOONGOON"],
        "CHINI":["CHEE NEE","CHEENI","CHINEE"],
        "OISHI":["OY SHE","OI SHE","OYSHEE"],
    }
    words=[base,clean(sound),*variants.get(compact,[])]
    if len(base)>=4 and " " not in base:
        half=len(base)//2
        if base[:half]==base[half:]:
            words.append(base[:half]+" "+base[half:])
        for a,b in [("EE","I"),("OO","U"),("AA","A"),("PH","F")]:
            if a in base: words.append(base.replace(a,b))
        if base.endswith("I"):words.append(base[:-1]+"EE")
        if base.endswith("Y"):words.append(base[:-1]+"IE")
    items=list(dict.fromkeys(w for w in words if 2<=len(w.replace(" ",""))<=36))
    if not items:raise ValueError("Use an English spelling for "+name)
    return items,compact=="OISHI"


def check_model():
    files = ["tokens.txt", "bpe.model"] + [
        x + "-epoch-99-avg-1-chunk-16-left-128.int8.onnx"
        for x in ("encoder", "decoder", "joiner")
    ]
    missing = [f for f in files if not (d / f).is_file()]
    if missing:
        raise FileNotFoundError(
            "Streaming model incomplete: " + ", ".join(missing)
        )


def make_model(name, sound, aliases, level):
    import sentencepiece
    import sherpa_onnx
    import tempfile

    check_model()
    labels = [name] + aliases
    words = []
    for i, item in enumerate(labels):
        for word in spellings(item, sound if i == 0 else "")[0]:
            if word not in words:
                words.append(word)

    special = spellings(name, sound)[1]
    sp = sentencepiece.SentencePieceProcessor(model_file=str(d / "bpe.model"))

    def model(kind):
        return str(next(d.glob(kind + "-*.int8.onnx")))

    # Sherpa reads the hotwords and BPE vocabulary when creating the recognizer.
    with tempfile.TemporaryDirectory(dir=str(HERE)) as folder:
        folder = Path(folder)
        hot = folder / "hotwords.txt"
        vocab = folder / "bpe.vocab"

        encoded = []
        for word in words:
            pieces = list(sp.encode(word, out_type=str))
            encoded.append(" ".join(pieces) if pieces else word)
        hot.write_text("\n".join(encoded) + "\n", encoding="utf-8")

        with vocab.open("w", encoding="utf-8") as out:
            for i in range(sp.get_piece_size()):
                out.write(
                    sp.id_to_piece(i) + " " + str(sp.get_score(i)) + "\n"
                )

        engine = sherpa_onnx.OnlineRecognizer.from_transducer(
            tokens=str(d / "tokens.txt"),
            encoder=model("encoder"),
            decoder=model("decoder"),
            joiner=model("joiner"),
            num_threads=1,
            decoding_method="modified_beam_search",
            max_active_paths=4,
            enable_endpoint_detection=True,
            rule1_min_trailing_silence=0.65,
            rule2_min_trailing_silence=0.35,
            rule3_min_utterance_length=10.0,
            hotwords_file=str(hot),
            hotwords_score=2.5,
            modeling_unit="bpe",
            bpe_vocab=str(vocab),
            model_type="zipformer2",
        )

    return engine, special


def make_whisper_model(name, sound, aliases, level):
    from faster_whisper import WhisperModel

    labels = [name] + aliases
    special = spellings(name, sound)[1]

    model = WhisperModel(
        "small",
        device="cpu",
        compute_type="int8",
        cpu_threads=1,
        num_workers=1,
    )
    return model, special


import numpy as np, webrtcvad

# Quantized neural network weights trained on synthetic en, bn and hi speech.
# Data only, one scale and a signed byte per weight, no object deserialization.
import base64

params = base64.b64decode(b"""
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
AZIeXEocqKCrrZ8+txEAsZ+BoxnNHybekzp/
""")


def layer(shape):
    global params
    scale = np.frombuffer(params, dtype="<f4", count=1)[0]
    n = int(np.prod(shape))
    v = np.frombuffer(params, dtype="i1", offset=4, count=n).reshape(shape) * scale
    params = params[n + 4 :]
    return v


A, a, B, b = [layer(shape) for shape in [(228, 32), (32,), (32, 1), (1,)]]
import numpy as np

bands = np.array(
    [1, 4, 6, 8, 10, 13, 16, 19, 23, 27, 32, 38, 45, 54, 64, 76, 90, 107, 128]
)


def spectrum(x):
    f = np.lib.stride_tricks.sliding_window_view(x, 400)[::160]
    p = np.abs(np.fft.rfft(f * np.hanning(400), 512))
    return np.log(np.add.reduceat(p, bands, axis=1) + 1.0)


def features(w):
    w = w - w.mean(1, keepdims=True)
    w -= 0.82 * w.mean(2, keepdims=True)
    return (
        (w / (np.sqrt((w * w).mean((1, 2), keepdims=True)) + 0.12))
        .reshape(len(w), -1)
        .astype("float32")
    )


def windows(f, step=2):
    allw = []
    for n in (25, 33, 43, 56, 73, 90):
        ends = np.arange(len(f) - 1, len(f) - 11, -step)[:, None, None]
        offsets = np.linspace(n - 1, 0, 36).round().astype(int).reshape(1, 12, 3)
        if len(ends):
            allw.append(f[ends - offsets].mean(2))
    return features(np.concatenate(allw))


def local_profile(name,sound,special):
    return (A,a,B,b) if special else None


def nickname_profiles(configured):
    presets = {"gungun":7.0, "chini":6.2}
    result = {}
    for nickname in configured:
        key = re.sub("[^a-z]", "", nickname.casefold())
        if key in presets and key not in result:
            with np.load(HERE / (key+".weights.npz"),allow_pickle=False) as f:
                result[key] = (presets[key],tuple(f[k] for k in ("W","bias","out","base")))
    try:
        from enrollment import load
        result.update(load(configured))
    except (OSError, ValueError, ImportError):
        pass
    return result





class WakeNameDetector:
    """One shared acoustic model, configured with each installer's name."""

    def __init__(self, labels, sound=""):
        import tempfile
        import sentencepiece
        import sherpa_onnx

        self.root = HERE / "models" / "kws-english"
        self.labels = {}
        self.keyword_path = None

        sp = sentencepiece.SentencePieceProcessor(
            model_file=str(self.root / "bpe.model")
        )

        encoded = []
        for i, label in enumerate(labels):
            variants = spellings(label, sound if i == 0 else "")[0]
            for phrase in variants:
                key = " ".join(
                    re.sub(r"[^A-Z ]", " ", phrase.upper()).split()
                )
                if not key:
                    continue
                self.labels[key] = label
                pieces = list(sp.encode(key, out_type=str))
                if pieces:
                    line = " ".join(pieces)
                    if line not in encoded:
                        encoded.append(line)

        if not encoded:
            raise ValueError("No usable wake-name pronunciations were generated.")

        fd, filename = tempfile.mkstemp(
            prefix="auris-wake-", suffix=".txt"
        )
        import os
        os.close(fd)
        self.keyword_path = Path(filename)
        self.keyword_path.write_text(
            "\n".join(encoded) + "\n", encoding="utf-8"
        )

        def model(kind):
            matches = sorted(
                self.root.glob(kind + "-*.int8.onnx")
            )
            if not matches:
                raise FileNotFoundError(
                    "Missing KWS model: " + kind + "-*.int8.onnx"
                )
            return str(matches[0])

        required = [
            self.root / "tokens.txt",
            self.root / "bpe.model",
        ]
        missing = [str(f) for f in required if not f.is_file()]
        if missing:
            raise FileNotFoundError("Missing KWS files: " + ", ".join(missing))

        self.spotter = sherpa_onnx.KeywordSpotter(
            tokens=str(self.root / "tokens.txt"),
            encoder=model("encoder"),
            decoder=model("decoder"),
            joiner=model("joiner"),
            keywords_file=str(self.keyword_path),
            num_threads=1,
            sample_rate=16000,
            feature_dim=80,
            max_active_paths=4,
            keywords_score=1.0,
            keywords_threshold=0.25,
            num_trailing_blanks=1,
            provider="cpu",
        )
        self.stream = self.spotter.create_stream()

    def reset(self):
        self.spotter.reset_stream(self.stream)

    def feed(self, audio):
        import numpy as np

        samples = (
            audio.reshape(-1).astype("float32") / 32768.0
        )
        self.stream.accept_waveform(16000, samples)

        while self.spotter.is_ready(self.stream):
            self.spotter.decode_stream(self.stream)

        result = self.spotter.get_result(self.stream)
        if not result:
            return ""

        self.spotter.reset_stream(self.stream)

        candidate = result
        try:
            parsed = json.loads(result)
            if isinstance(parsed, dict):
                candidate = parsed.get("keyword", result)
        except (ValueError, TypeError):
            pass

        candidate = " ".join(
            re.sub(r"[^A-Z ]", " ", str(candidate).upper()).split()
        )

        if candidate in self.labels:
            return self.labels[candidate]

        compact = candidate.replace(" ", "")
        for phrase, label in self.labels.items():
            if phrase.replace(" ", "") == compact:
                return label

        return ""

class Calls:
    def __init__(self, k, special, params, level, profiles=None, primary_name=None, wake=None):
        self.profiles = profiles or {}
        self.wake = wake
        self.label = ""
        self.adjust = (70-level)*.065
        self.bias = (70-level)*.02
        self.params = params
        self.primary_label = primary_name or "User"
        self.k, self.special = k, special
        self.stream = None
        self.vad = webrtcvad.Vad(1)
        self.quiet = 20
        self.buf = np.zeros(17600, dtype="int16")
        self.cooldown = 0

        self.audio_queue = queue.Queue()
        self.result_queue = queue.Queue()
        self.speech_frames = []
        self.pre_speech = []
        self.silence_frames = 0
        self.prompt = ""
        self.worker = None

        if k is not None:
            self.worker = threading.Thread(
                target=self._transcribe_worker, daemon=True
            )
            self.worker.start()

    def _transcribe_worker(self):
        import ctypes
        ole32 = ctypes.OleDLL("ole32")
        ole32.CoUninitialize.restype = None
        initialized = False
        try:
            hr = ole32.CoInitializeEx(None, 0)
            initialized = True
            while True:
                audio = self.audio_queue.get()
                try:
                    samples = np.concatenate(audio).astype("float32") / 32768.0
                    segments, _ = self.k.transcribe(
                        samples,
                        language=None,
                        task="transcribe",
                        beam_size=3,
                        initial_prompt=self.prompt or None,
                        hotwords=self.hotwords or None,
                        condition_on_previous_text=False,
                        vad_filter=False,
                    )
                    text = " ".join(segment.text.strip() for segment in segments)
                    if text.strip(): print("AURIS WHISPER:", text.strip(), flush=True)
                    if text.strip():
                        self.result_queue.put(text.strip())
                except Exception:
                    self.result_queue.put("")
        finally:
            if initialized:
                ole32.CoUninitialize()

    def _match_transcript(self, transcript):
        from difflib import SequenceMatcher

        self.label = ""
        raw = transcript.strip()
        legacy = getattr(self, "labels", {}).get(raw)
        if legacy:
            self.label = legacy
            return True

        text = " ".join(re.sub(r"[^A-Z ]", " ", transcript.upper()).split())
        if not text:
            return False

        legacy = getattr(self, "labels", {}).get(text)
        if legacy:
            self.label = legacy
            return True

        phrases = getattr(self, "phrases", {})
        tokens = text.split()

        # Exact phrase matching always has priority.
        for phrase, label in sorted(
            phrases.items(), key=lambda item: len(item[0]), reverse=True
        ):
            if phrase and (" " + phrase + " ") in (" " + text + " "):
                self.label = label
                return True

        # Compare complete spoken words and short word sequences.
        # Short names require a stricter match to reduce false activations.
        for phrase, label in phrases.items():
            target = phrase.replace(" ", "")
            if len(target) < 4:
                continue

            count = max(1, len(phrase.split()))
            threshold = 0.82 if len(target) <= 5 else 0.86

            for start in range(len(tokens)):
                for size in range(max(1, count - 1), count + 2):
                    candidate = "".join(tokens[start:start + size])
                    if not candidate:
                        continue
                    score = SequenceMatcher(None, target, candidate).ratio()
                    if score >= threshold:
                        self.label = label
                        return True

        return False

    def feed(self, x):
        x = x.reshape(-1).astype("int16")
        hits = sum(
            self.vad.is_speech(a.tobytes(), 16000)
            for a in x.reshape(5, 320)
        )
        speaking = hits >= 1
        self.quiet = 0 if speaking else self.quiet + 1

        self.buf[:-1600] = self.buf[1600:]
        self.buf[-1600:] = x

        if self.k is not None:
            if speaking:
                if not self.speech_frames:
                    self.speech_frames.extend(self.pre_speech)
                self.pre_speech = []
                self.silence_frames = 0
                self.speech_frames.append(x.copy())
            elif self.speech_frames:
                self.silence_frames += 1
                self.speech_frames.append(x.copy())
            else:
                self.pre_speech.append(x.copy())
                self.pre_speech = self.pre_speech[-2:]

            if self.speech_frames and (
                self.silence_frames >= 5 or len(self.speech_frames) >= 80
            ):
                utterance = self.speech_frames
                self.speech_frames = []
                self.silence_frames = 0
                if len(utterance) >= 3:
                    self.audio_queue.put(utterance)

        if self.cooldown:
            self.cooldown -= 1
            return ""

        self.label = ""
        found = False

        if self.wake is not None:
            wake_label = self.wake.feed(x)
            if wake_label:
                self.label = wake_label
                found = True

        if not found:
            try:
                while True:
                    transcript = self.result_queue.get_nowait()
                    if transcript and self._match_transcript(transcript):
                        found = True
                        break
            except queue.Empty:
                pass

        # Preserve the existing acoustic nickname profiles.
        if (self.params is not None or self.profiles) and np.max(
            np.abs(self.buf[-8000:].astype(float))
        ) >= 90:
            z = windows(spectrum(self.buf))

            if self.params is not None and not found:
                W, a1, V, b1 = self.params
                if (np.maximum(z @ W + a1, 0) @ V + b1).max() >= 2.8 + self.bias:
                    found = True
                    self.label = self.primary_label

            best = 0
            for key, (threshold, weights) in self.profiles.items():
                W, bias, out, base = weights
                margin = float(
                    (np.maximum(z @ W + bias, 0) @ out + base).max()
                ) - threshold - self.adjust
                if margin > best:
                    found = True
                    self.label = key.capitalize()
                    best = margin

        if found:
            self.cooldown = 8
            return True
        return ""



from conversation import Conversation, Player

hold = threading.Event()


import queue
updates=queue.Queue()

def prepare(cfg):
    names=[cfg["name"]]+cfg["aliases"]
    engine,special=make_whisper_model(cfg["name"],cfg["sound"],cfg["aliases"],cfg["level"])
    weights=nickname_profiles(names)
    params=local_profile(cfg["name"],cfg["sound"],special)
    from auris_phonwake import PhonMatchWake
    wake=PhonMatchWake(names, cfg["sound"])
    def fresh():
        wake.reset()
        det=Calls(engine,special,params,cfg["level"],weights,primary_name=cfg["name"],wake=wake)
        det.labels = {
            "NAME" + str(i): label for i, label in enumerate(names)
        }
        det.phrases = {}
        prompt_words = []
        for i, label in enumerate(names):
            prompt_words.extend(spellings(
                label, cfg["sound"] if i == 0 else ""
            )[0])
        det.prompt = "Names to recognize: " + ", ".join(
            dict.fromkeys(names + prompt_words)
        )
        det.hotwords = ", ".join(dict.fromkeys(names + prompt_words))
        for i, label in enumerate(names):
            for phrase in spellings(
                label, cfg["sound"] if i == 0 else ""
            )[0]:
                key = " ".join(
                    re.sub(r"[^A-Z ]", " ", phrase.upper()).split()
                )
                det.phrases[key] = label
        return det
    return names,fresh

def reload_worker():
    while not stop.is_set():
        cfg=updates.get()
        while not updates.empty():cfg=updates.get()
        try:
            result=prepare(cfg)
            ready.put((result,None))
        except Exception as e:
            ready.put((None,str(e)))

ready=queue.Queue()

def control(pipe):
    for line in pipe:
        if line.strip()==b"H":hold.set()
        elif line.strip()==b"X":break
        else:
            from modes import effective
            updates.put(effective(json.loads(line)))
    stop.set()


async def monitor(cfg):
    from modes import effective
    cfg=effective(cfg)
    import sounddevice as sd

    mic = cfg["device"]
    if mic is not None and sd.query_devices(mic)["name"] != cfg["device_name"]:
        raise ValueError("Microphone changed. Refresh the device list.")
    sd.check_input_settings(device=mic, channels=1, samplerate=16000, dtype="int16")
    configured,fresh=prepare(cfg)
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as Manager,
        GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status,
    )
    import winrt.windows.foundation.collections
    threading.Thread(target=reload_worker,daemon=True).start()
    det=None
    def refresh():
        nonlocal configured,fresh,det
        if ready.empty():return
        result,error=ready.get()
        if error:
            tell("update","Update failed · previous names active · "+error)
            return
        configured,fresh=result
        det=fresh()
        tell("update","Active · "+", ".join(configured))
    if cfg.get("test_names"):
        det = fresh()
        with sd.InputStream(device=mic,samplerate=16000,channels=1,dtype="int16",blocksize=1600) as stream:
            tell("listening","Testing · say one name at a time · " + ", ".join(configured))
            while not stop.is_set():
                x,gap = stream.read(1600)
                refresh()
                if gap:
                    det = fresh()
                    continue
                if det.feed(x):
                    tell("listening",time.strftime("%H:%M:%S")+"   "+det.label+" matched · test only")
                tell("meter","",level=min(1,float(np.max(np.abs(x.astype(float))))/8500),left=None)
        return
    if cfg["preset"]=="Gaming":
        policy=Conversation(cfg["delay"],cfg["adaptive"])
        lowered=False
        with sd.InputStream(device=mic,samplerate=16000,channels=1,dtype="int16",blocksize=1600) as stream:
            det=fresh()
            tell("listening","Gaming · listening for "+", ".join(configured))
            while not stop.is_set():
                x,gap=stream.read(1600)
                refresh()
                if stop.is_set():break
                if gap:
                    det=fresh()
                    policy.feed(False,gap=True)
                    continue
                called=bool(det.feed(x))
                if called and not lowered:
                    policy.reset()
                    lowered=True
                    tell("duck","Lowering app volume")
                if lowered and policy.feed(det.quiet==0,called):
                    lowered=False
                    tell("restore","Restoring app volume")
                tell("meter","",level=min(1,float(np.max(np.abs(x.astype(float))))/8500),
                    speech=det.quiet==0,left=policy.left if lowered else None)
        return
    ctl = Player(
        await Manager.request_async(),
        Status,
        Conversation(cfg["delay"], cfg["adaptive"]),
        tell,
    )
    ctl.target=cfg.get("target","Auto")
    while not stop.is_set():
        if ctl.selected() is None:
            tell("waiting", "Waiting for playback · microphone idle")
            while not stop.is_set() and ctl.selected() is None:
                refresh()
                await asyncio.sleep(0.4)
                if ctl.last_report.startswith(("No Windows","Windows media scan failed")):
                    if time.monotonic()-getattr(ctl,"retry",0)>4:
                        ctl.retry=time.monotonic()
                        try:ctl.manager=await Manager.request_async()
                        except Exception:pass
            continue
        refresh()
        det = fresh()
        with sd.InputStream(
            device=mic, samplerate=16000, channels=1, dtype="int16", blocksize=1600
        ) as stream:
            tell("listening", "Listening for " + ", ".join(configured))
            while not stop.is_set():
                x, gap = stream.read(1600)
                refresh()
                if stop.is_set():
                    break
                if gap:
                    if hold.is_set() and ctl.owner is not None:
                        ctl.release("Resume in your player")
                        break
                    det = fresh()
                    if ctl.owner is not None:
                        ctl.policy.feed(False, gap=True)
                    continue
                if ctl.owner is None and ctl.selected() is None:
                    break
                called = bool(det.feed(x))
                if called and ctl.owner is None:
                    hold.clear()
                    await ctl.hit()
                if stop.is_set():
                    break
                if ctl.owner is not None:
                    await ctl.step(
                        det.quiet == 0, called, hold=hold.is_set() or stop.is_set()
                    )
                    if ctl.owner is None:
                        break
                tell(
                    "meter",
                    "",
                    level=min(1, float(np.max(np.abs(x.astype(float)))) / 8500),
                    speech=det.quiet == 0,
                    left=ctl.policy.left if ctl.owner is not None else None,
                )
                await asyncio.sleep(0)


if __name__ == "__main__":
    try:
        pipe = sys.stdin.buffer.raw
        cfg = json.loads(pipe.readline())

        threading.Thread(target=control,args=(pipe,),daemon=True).start()
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        asyncio.run(monitor(cfg))
    except InterruptedError:
        pass
    except Exception:
        import traceback
        report = traceback.format_exc()
        try:
            with open(HERE / "listener-crash.log", "a", encoding="utf-8") as f:
                f.write("\\n--- " + time.strftime("%Y-%m-%d %H:%M:%S") + " ---\\n")
                f.write(report + "\\n")
        except Exception:
            pass
        tell("error", report[-1800:])
        print(report, file=sys.stderr, flush=True)
        sys.exit(1)

