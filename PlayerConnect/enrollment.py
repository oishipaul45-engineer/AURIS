"""AURIS local wake-name enrollment engine."""
from pathlib import Path
import json, re, time
import numpy as np

HERE = Path(__file__).resolve().parent
STORE = Path.home() / "AppData" / "Local" / "AurisCentre" / "enrollment"
STORE.mkdir(parents=True, exist_ok=True)

def clean_name(value):
    value = re.sub(r"[^a-z0-9]+", "-", value.casefold()).strip("-")
    if not value:
        raise ValueError("Invalid wake name.")
    return value

def extract(samples):
    from listener import spectrum, windows
    rows = []
    for audio in samples:
        audio = np.asarray(audio, dtype=np.int16).reshape(-1)
        if len(audio) < 8000:
            continue
        if len(audio) < 17600:
            audio = np.pad(audio, (0, 17600-len(audio)))
        else:
            audio = audio[-17600:]
        rows.append(windows(spectrum(audio)))
    if not rows:
        raise ValueError("Not enough usable recordings.")
    return np.concatenate(rows).astype("float32")

def train(positive, negative, name):
    pos, neg = extract(positive), extract(negative)
    if len(pos) < 10 or len(neg) < 10:
        raise ValueError("Record more positive and negative samples.")

    rng = np.random.default_rng(2026)
    X = np.concatenate([pos, neg])
    y = np.concatenate([np.ones(len(pos)), np.zeros(len(neg))])
    order = rng.permutation(len(X))
    X, y = X[order], y[order]

    # Keep features in the same representation used by listener.py.

    W = rng.normal(0, .035, (X.shape[1], 32)).astype("float32")
    b = np.zeros(32, dtype="float32")
    out = rng.normal(0, .035, (32, 1)).astype("float32")
    base = np.zeros(1, dtype="float32")

    for _ in range(180):
        h = np.maximum(X @ W + b, 0)
        pred = (h @ out + base).reshape(-1)
        err = np.clip(pred-y, -2, 2)
        dh = (err[:,None] @ out.T) * (h > 0)
        W -= .006 * (X.T @ dh) / len(X)
        b -= .006 * dh.mean(0)
        out -= .006 * (h.T @ err[:,None]) / len(X)
        base -= .006 * err.mean(0)

    pscore = (np.maximum(pos @ W+b,0) @ out+base).reshape(-1)
    nscore = (np.maximum(neg @ W+b,0) @ out+base).reshape(-1)
    threshold = float((np.percentile(pscore, 10)+np.percentile(nscore, 99))/2)
    if np.percentile(pscore, 10) <= np.percentile(nscore, 99):
        raise ValueError("Voice samples overlap too much. Please re-record more clearly.")

    key = clean_name(name)
    dest = STORE / (key + ".npz")
    temp = STORE / (key + ".tmp.npz")
    np.savez_compressed(temp, W=W, bias=b, out=out, base=base,
                        threshold=np.array([threshold], dtype="float32"),
                        mean=mean, std=std)
    temp.replace(dest)
    return {"profile": str(dest), "positive_samples": len(positive),
            "negative_samples": len(negative), "threshold": threshold}

def load(names):
    result = {}
    for name in names:
        key = clean_name(name)
        path = STORE / (key + ".npz")
        if not path.exists():
            continue
        with np.load(path, allow_pickle=False) as f:
            weights = tuple(f[k] for k in ("W","bias","out","base"))
            result[key] = (float(f["threshold"][0]), weights)
    return result
