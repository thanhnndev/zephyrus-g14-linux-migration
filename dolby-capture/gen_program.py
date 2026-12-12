# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["numpy", "scipy", "soundfile"]
# ///
"""Generate the phase-2 measurement program: data2/program2.wav + data2/program2.json.

Blocks (separated by silence):
  ref_*    : 5 s sweep at −20 dBFS (L+R, L, R) to tie in with phase 1
  lvl_*    : 2 s of steady pink noise at that level + 3 s sweep, levels −60…−1 dBFS (level-dependent response, compression curve)
  step_*   : pink-noise level steps (attack/release of the leveler/DRC)
  speech_* : speech, speech + fake music bed, bed alone, speech-shaped noise (dialog enhancer)
  corr_*   : stereo pink noise with different correlation coefficients (upmix/virtualizer)
  tone_*   : loud low-frequency sines (virtual bass, harmonic generation)

Needs data2/speech_raw.wav (any mono speech recording).
"""
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

FS = 48000
OUT = Path(__file__).parent / "data2"
rng = np.random.default_rng(20261211)


def db(x):
    return 10 ** (x / 20)


def pink(n):
    X = np.fft.rfft(rng.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / FS)
    X[1:] /= np.sqrt(f[1:]); X[0] = 0
    X[f < 15] = 0
    x = np.fft.irfft(X, n)
    return x / np.sqrt(np.mean(x ** 2))      # RMS = 1


def sweep(T, f1=20.0, f2=20000.0):
    n = int(T * FS); t = np.arange(n) / FS; r = np.log(f2 / f1)
    s = np.sin(2 * np.pi * f1 * T / r * (np.exp(t * r / T) - 1))
    nf = int(0.05 * FS)
    s[:nf] *= np.sin(np.linspace(0, np.pi / 2, nf)) ** 2
    s[-nf:] *= np.cos(np.linspace(0, np.pi / 2, nf)) ** 2
    return s


def fade(x, ms=20):
    n = int(ms / 1000 * FS); w = np.sin(np.linspace(0, np.pi / 2, n)) ** 2
    x = x.copy(); x[:n] *= w[:, None] if x.ndim == 2 else w; x[-n:] *= (w[::-1][:, None] if x.ndim == 2 else w[::-1])
    return x


parts, segs, pos = [], [], 0


def add(x, seg=None):
    global pos
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    if seg is not None:
        seg = dict(seg, start=pos, len=len(x)); segs.append(seg)
    parts.append(x); pos += len(x)


def gap(s=1.0):
    add(np.zeros((int(s * FS), 2)))


gap(1.0)
# --- ref sweeps
sw5 = sweep(5.0) * db(-20)
for name, gl, gr in (("ref_both", 1, 1), ("ref_left", 1, 0), ("ref_right", 0, 1)):
    add(np.stack([sw5 * gl, sw5 * gr], 1), {"type": "sweep", "name": name, "level_db": -20, "T": 5.0})
    gap(1.5)

# --- level series
sw3 = sweep(3.0)
for L in (-60, -50, -40, -30, -24, -18, -12, -6, -3, -1):
    nz_ = pink(2 * FS)
    g = min(db(L - 3), db(min(L, -1)) / np.abs(nz_).max())   # RMS = L−3 but peak does not exceed min(L, −1) dBFS
    add(fade(nz_ * g), {"type": "settle", "name": f"settle_{L}", "level_db": float(20 * np.log10(g))})
    add(np.zeros((int(0.05 * FS), 2)))
    add(sw3 * db(L), {"type": "sweep", "name": f"lvl_{L}", "level_db": L, "T": 3.0})
    gap(1.0)

# --- level steps (pink noise, RMS levels)
for name, lo, hi in (("step_40_16", -40, -16), ("step_30_20", -30, -20)):
    n1, n2, n3 = 3 * FS, 3 * FS, 5 * FS
    env = np.concatenate([np.full(n1, db(lo)), np.full(n2, db(hi)), np.full(n3, db(lo))])
    add(fade(pink(len(env)) * env), {"type": "step", "name": name, "lo_db": lo, "hi_db": hi,
                                      "t_up": 3.0, "t_down": 6.0})
    gap(1.5)

# --- speech
sp, sfs = sf.read(OUT / "speech_raw.wav", dtype="float64")
if sfs != FS:
    sp = resample_poly(sp, FS, sfs)
nz = np.abs(sp) > 1e-4
sp = sp[np.argmax(nz): len(sp) - np.argmax(nz[::-1])]
sp = sp / np.sqrt(np.mean(sp[np.abs(sp) > 0.01 * np.abs(sp).max()] ** 2))  # RMS (of the voiced part) = 1
n = len(sp)
bed = pink(n)
# noise with the same long-term spectrum as the speech (speech-shaped noise)
S = np.abs(np.fft.rfft(sp)); ph = np.exp(2j * np.pi * rng.random(len(S)))
ssn = np.fft.irfft(S * ph, n); ssn /= np.sqrt(np.mean(ssn ** 2))
add(fade(sp * db(-20)), {"type": "speech", "name": "speech_only", "level_db": -20}); gap(1.0)
add(fade(sp * db(-20) + bed * db(-30)), {"type": "speech", "name": "speech_bed", "level_db": -20, "bed_db": -30}); gap(1.0)
add(fade(bed * db(-30)), {"type": "speech", "name": "bed_only", "level_db": -30}); gap(1.0)
add(fade(ssn * db(-23)), {"type": "speech", "name": "ssn", "level_db": -23}); gap(1.0)

# --- correlation (stereo pink)
for rho in (1.0, 0.5, 0.0, -1.0):
    a, b = pink(4 * FS), pink(4 * FS)
    l = a; r = rho * a + np.sqrt(max(0.0, 1 - rho ** 2)) * b
    add(fade(np.stack([l, r], 1) * db(-20)), {"type": "corr", "name": f"corr_{rho:+.1f}", "rho": rho, "level_db": -20})
    gap(1.0)

# --- low tones
for f in (35, 50, 70, 100, 150, 220):
    t = np.arange(int(1.5 * FS)) / FS
    add(fade(np.sin(2 * np.pi * f * t) * db(-12)), {"type": "tone", "name": f"tone_{f}", "freq": f, "level_db": -12})
    gap(1.0)

prog = np.concatenate(parts).astype(np.float32)
OUT.mkdir(exist_ok=True)
sf.write(OUT / "program2.wav", prog, FS, subtype="FLOAT")
(OUT / "program2.json").write_text(json.dumps({"fs": FS, "segments": segs}, indent=2), encoding="utf-8")
print(f"program2: {len(prog)/FS:.1f} s, {len(segs)} blocks, peak {20*np.log10(np.abs(prog).max()):.1f} dBFS")
