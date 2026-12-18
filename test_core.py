import numpy as np, core

sr = 16000
t = np.arange(sr // 2) / sr
x = np.concatenate([np.sin(2 * np.pi * 440 * t), np.zeros(1600), np.sin(2 * np.pi * 330 * t)]).astype(np.float32)
assert [n[2] for n in core.notes(x, sr)] == [69, 64], core.notes(x, sr)
assert core.to_midi(x, sr)[:4] == b"MThd"
y = core.cut(np.ones((sr, 2), np.float32), sr, 0.25, 0.75, fade=0.1)
assert y.shape == (sr // 2, 2) and y[0, 0] == 0 and y[len(y) // 2, 0] == 1
c = np.zeros(sr * 8, np.float32)
c[:: sr // 2] = 1  # clicks at 120 BPM
assert abs(core.bpm(c, sr) - 120) < 3, core.bpm(c, sr)
print("ok")
