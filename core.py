"""Audio core: numpy only, so it runs natively and inside Pyodide (wasm) unchanged."""
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view as _win


def _mono(x):
    x = np.asarray(x, dtype=np.float32)
    return x.mean(axis=1) if x.ndim > 1 else x


def _decimate(x, sr, target=16000):
    f = max(1, sr // target)
    n = len(x) // f * f
    return x[:n].reshape(-1, f).mean(axis=1), sr // f


def cut(x, sr, start=0.0, end=None, fade=0.0, norm=False):
    """Return x[start:end] (seconds) with linear fade in/out (seconds) and optional peak normalize."""
    x = np.asarray(x, dtype=np.float32)
    end = len(x) / sr if end is None else end
    if not 0 <= start < end:
        raise ValueError("need 0 <= start < end")
    y = x[int(start * sr):int(end * sr)].copy()
    k = min(int(fade * sr), len(y) // 2)
    if k > 0:
        r = np.linspace(0, 1, k, dtype=np.float32)
        r = r.reshape(-1, *([1] * (y.ndim - 1)))
        y[:k] *= r
        y[-k:] *= r[::-1]
    p = np.abs(y).max() if len(y) else 0
    return y * (0.99 / p) if norm and p > 0 else y


def _f0(x, sr, n=1024, hop=256):
    """Per-frame pitch (Hz, 0 = unvoiced) by FFT autocorrelation, plus frame rms."""
    if len(x) < n:
        x = np.pad(x, (0, n - len(x)))
    w = _win(x, n)[::hop]
    hann = np.hanning(n).astype(np.float32)
    lo, hi = max(2, int(sr / 2000)), min(n - 1, int(sr / 60))
    f0, rms = [], []
    for i in range(0, len(w), 2048):
        b = w[i:i + 2048] * hann
        rms.append(np.sqrt((b ** 2).mean(axis=1)))
        ac = np.fft.irfft(np.abs(np.fft.rfft(b, 2 * n)) ** 2)[:, :n]
        r = ac / (ac[:, :1] + 1e-9)
        s = r[:, lo:hi]
        pk = np.zeros(s.shape, bool)
        pk[:, 1:-1] = (s[:, 1:-1] >= s[:, :-2]) & (s[:, 1:-1] > s[:, 2:])
        mx = np.where(pk, s, 0).max(axis=1)
        # first strong peak, not the tallest: avoids octave-down errors
        lag = lo + np.argmax(pk & (s >= 0.9 * mx[:, None]), axis=1)
        f0.append(np.where(mx > 0.6, sr / lag, 0))
    return np.concatenate(f0), np.concatenate(rms)


def notes(x, sr, min_frames=4):
    """Monophonic notes as (start_s, end_s, midi_note, velocity)."""
    x, sr = _decimate(_mono(x), sr)
    hop = 256
    f0, rms = _f0(x, sr, hop=hop)
    voiced = (f0 > 0) & (rms > 0.05 * max(rms.max(), 1e-9))
    m = np.where(voiced, np.round(69 + 12 * np.log2(np.maximum(f0, 1) / 440)), -1).astype(int)
    cuts = np.flatnonzero(np.diff(m)) + 1
    out = []
    for a, b in zip(np.r_[0, cuts], np.r_[cuts, len(m)]):
        if m[a] >= 0 and b - a >= min_frames:
            vel = int(40 + 87 * rms[a:b].mean() / rms.max())
            out.append((a * hop / sr, b * hop / sr, int(m[a]), min(vel, 127)))
    return out


def _vlq(n):
    b = [n & 0x7F]
    while n >> 7:
        n >>= 7
        b.append(0x80 | (n & 0x7F))
    return bytes(b[::-1])


def to_midi(x, sr, tempo=120):
    """Single-track Standard MIDI File bytes from monophonic audio."""
    tpq = 480
    t = lambda s: int(round(s * tempo / 60 * tpq))
    ev = []
    for a, b, n, v in notes(x, sr):
        ev += [(t(a), 1, bytes([0x90, n, v])), (t(b), 0, bytes([0x80, n, 0]))]
    ev.sort()
    body = b"\x00\xff\x51\x03" + (60_000_000 // tempo).to_bytes(3, "big")
    last = 0
    for tick, _, d in ev:
        body += _vlq(tick - last) + d
        last = tick
    body += b"\x00\xff\x2f\x00"
    return b"MThd\0\0\0\6\0\0\0\1" + tpq.to_bytes(2, "big") + b"MTrk" + len(body).to_bytes(4, "big") + body


def bpm(x, sr):
    # shortcut: 10 ms onset grid gives ~±1-2 BPM resolution; refine with finer hop if needed
    x, sr = _decimate(_mono(x), sr, 8000)
    h = sr // 100
    e = np.sqrt((x[:len(x) // h * h].reshape(-1, h) ** 2).mean(axis=1))
    o = np.maximum(np.diff(e), 0)
    o = o - o.mean()
    ac = np.correlate(o, o, "full")[len(o) - 1:]
    lo, hi = 30, min(100, len(ac) - 1)  # 200..60 BPM
    if hi <= lo:
        raise ValueError("audio too short")
    return 6000 / (lo + int(np.argmax(ac[lo:hi + 1])))
