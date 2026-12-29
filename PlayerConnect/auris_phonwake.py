import threading
import queue
import numpy as np
from naptrap import load_model

_MODEL = None
_MODEL_LOCK = threading.Lock()

def shared_model():
    global _MODEL
    with _MODEL_LOCK:
        if _MODEL is None:
            _MODEL = load_model("phonmatchnet")
        return _MODEL


class PhonMatchWake:
    """Runtime name matching using one shared phoneme-based model."""

    def __init__(self, names, sound=""):
        self.model = shared_model()
        self.keywords = []

        variants = {
            "GUNGUN": ["GUN GUN", "GOON GOON"],
            "CHINI": ["CHEE NEE", "CHEENI"],
            "OISHI": ["OY SHE", "OI SHE", "OYSHEE"],
        }

        seen = set()

        for i, name in enumerate(names):
            candidates = [name]

            if i == 0 and sound:
                candidates.append(sound)

            candidates.extend(
                variants.get(name.upper().replace(" ", ""), [])
            )

            for candidate in candidates:
                candidate = " ".join(str(candidate).split())
                key = candidate.casefold()

                if not candidate or key in seen:
                    continue

                seen.add(key)
                self.keywords.append(
                    (name, self.model.keyword(candidate))
                )

        if not self.keywords:
            raise ValueError("No usable wake names configured.")

        self.buffer = np.zeros(24000, dtype=np.int16)
        self.filled = 0
        self.since_check = 0
        self.cooldown = 0

        self.jobs = queue.Queue(maxsize=1)
        self.results = queue.Queue()
        self.lock = threading.Lock()
        self.busy = False
        self.last_error = ""

        self.worker = threading.Thread(
            target=self._work, daemon=True,
            name="AURIS-PhonMatch"
        )
        self.worker.start()

    def reset(self):
        self.buffer.fill(0)
        self.filled = 0
        self.since_check = 0
        self.cooldown = 0
        with self.lock:
            self.busy = False
        while not self.results.empty():
            try:
                self.results.get_nowait()
            except queue.Empty:
                break

    def _work(self):
        while True:
            audio = self.jobs.get()
            try:
                for label, keyword in self.keywords:
                    prediction = self.model.detect(
                        audio, keyword,
                        sample_rate=16000,
                        far=0.01
                    )
                    if prediction.accepted:
                        self.results.put(label)
                        break
            except Exception as exc:
                self.last_error = str(exc)
            finally:
                with self.lock:
                    self.busy = False
                self.jobs.task_done()

    def feed(self, audio):
        audio = np.asarray(audio).reshape(-1).astype(np.int16)

        if not len(audio):
            return ""

        n = len(audio)

        if n >= len(self.buffer):
            self.buffer[:] = audio[-len(self.buffer):]
            self.filled = len(self.buffer)
        else:
            self.buffer[:-n] = self.buffer[n:]
            self.buffer[-n:] = audio
            self.filled = min(len(self.buffer), self.filled + n)

        if self.cooldown:
            self.cooldown = max(0, self.cooldown - n)

        try:
            label = self.results.get_nowait()
            self.cooldown = 16000
            return label
        except queue.Empty:
            pass

        self.since_check += n

        if self.filled < len(self.buffer):
            return ""

        if self.since_check < 8000 or self.cooldown:
            return ""

        self.since_check %= 8000

        with self.lock:
            if self.busy:
                return ""
            self.busy = True

        clip = self.buffer.astype(np.float32) / 32768.0

        try:
            self.jobs.put_nowait(clip)
        except queue.Full:
            with self.lock:
                self.busy = False

        return ""