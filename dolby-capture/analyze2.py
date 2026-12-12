# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["numpy", "scipy", "soundfile", "matplotlib"]
# ///
"""Analyse phase-2 recordings (data2/<label>/rec_1.wav). Writes data2/<label>/features.json.

uv run analyze2.py dynamic [movie_off ...]     (no arguments = all states)
"""
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import fftconvolve, sosfiltfilt, butter

ROOT = Path(__file__).parent / "data2"
FS = 48000
FREQS = np.geomspace(20, 20000, 300)
OCT3 = np.array([25, 31.5, 40, 50, 63, 80, 100, 125, 160, 200, 250, 315, 400, 500, 630, 800, 1000, 1250, 1600,
                 2000, 2500, 3150, 4000, 5000, 6300, 8000, 10000, 12500, 16000])


def inv_sweep(T, level_db, f1=20.0, f2=20000.0):
    n = int(T * FS); t = np.arange(n) / FS; r = np.log(f2 / f1)
    s = np.sin(2 * np.pi * f1 * T / r * (np.exp(t * r / T) - 1))
    nf = int(0.05 * FS)
    s[:nf] *= np.sin(np.linspace(0, np.pi / 2, nf)) ** 2; s[-nf:] *= np.cos(np.linspace(0, np.pi / 2, nf)) ** 2
    inv = s[::-1] * np.exp(-t * r / T)
    H = np.fft.rfft(fftconvolve(s, inv), 1 << 20); k = int(1000 / FS * (1 << 20))
    return inv / np.abs(H[k]) * 10 ** (-level_db / 20), n


def smooth_db(ir, frac=12):
    n = 1 << 18
    H = np.abs(np.fft.rfft(ir, n)) ** 2; f = np.fft.rfftfreq(n, 1 / FS)
    out = []
    for fc in FREQS:
        m = (f >= fc * 2 ** (-1 / (2 * frac))) & (f <= fc * 2 ** (1 / (2 * frac)))
        out.append(np.sqrt(H[m].mean()) if m.any() else np.nan)
    return 20 * np.log10(np.array(out) + 1e-12)


def band_rms_db(x):
    """RMS per 1/3 octave band (x is mono)."""
    X = np.abs(np.fft.rfft(x)) ** 2; f = np.fft.rfftfreq(len(x), 1 / FS)
    out = []
    for fc in OCT3:
        m = (f >= fc / 2 ** (1 / 6)) & (f < fc * 2 ** (1 / 6))
        out.append(10 * np.log10(X[m].sum() / len(x) ** 2 * 2 + 1e-20))
    return np.array(out)


def rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)


def env_db(x, win=0.01):
    n = int(win * FS); k = len(x) // n
    return 10 * np.log10(np.mean(x[: k * n].reshape(k, n) ** 2, axis=1) + 1e-20)


def time_to(curve_db, t, frac=0.9):
    """Time (s) to cover `frac` of the way from the initial value to the final value."""
    a, b = np.median(curve_db[:5]), np.median(curve_db[-20:])
    if abs(b - a) < 0.5:
        return 0.0, float(b - a)
    target = a + frac * (b - a)
    idx = np.where((curve_db - target) * np.sign(b - a) >= 0)[0]
    return (float(t[idx[0]]) if len(idx) else float("nan")), float(b - a)


def analyze(label):
    prog, _ = sf.read(ROOT / "program2.wav", dtype="float64")
    segs = json.loads((ROOT / "program2.json").read_text(encoding="utf-8"))["segments"]
    rec, _ = sf.read(ROOT / label / "rec_1.wav", dtype="float64")
    rec = rec[:, :2]
    # align latency using the ref_both block
    rb = next(s for s in segs if s["name"] == "ref_both")
    a = rec[: rb["start"] + rb["len"] + 3 * FS].sum(1); b = prog[rb["start"]: rb["start"] + rb["len"]].sum(1)
    c = fftconvolve(a, b[::-1]); lag = int(np.argmax(np.abs(c))) - (len(b) - 1) - rb["start"]
    feat = {"label": label, "lag": lag, "freqs": FREQS.tolist(), "oct3": OCT3.tolist()}

    def R(s, pad=0):
        st = s["start"] + lag
        return rec[st: st + s["len"] + pad]

    def P(s):
        return prog[s["start"]: s["start"] + s["len"]]

    # --- sweeps: ref 2x2 + level series
    tf = {}
    for s in segs:
        if s["type"] != "sweep":
            continue
        inv, n = inv_sweep(s["T"], s["level_db"])
        y = R(s, pad=int(0.5 * FS))
        for ch, chn in ((0, "L"), (1, "R")):
            full = fftconvolve(y[:, ch], inv)
            ir = full[n - 1 - 2048: n - 1 + int(0.45 * FS)]
            tf[f"{s['name']}>{chn}"] = smooth_db(ir).tolist()
    feat["tf"] = tf
    lv = sorted(int(s["name"].split("_")[1]) for s in segs if s["name"].startswith("lvl_"))
    feat["levels"] = lv
    fi = [int(np.argmin(np.abs(FREQS - f))) for f in (50, 100, 300, 1000, 3000, 10000)]
    feat["level_gain"] = {str(L): [tf[f"lvl_{L}>L"][i] for i in fi] for L in lv}

    # --- steady noise before each sweep: per-band gain (skip the first 0.8 s)
    st_gain = {}
    for s in segs:
        if s["type"] == "settle":
            x = P(s)[int(0.8 * FS):, 0]; y = R(s)[int(0.8 * FS):, 0]
            st_gain[s["name"]] = {"in_db": rms_db(x), "out_db": rms_db(y),
                                  "band_gain": (band_rms_db(y) - band_rms_db(x)).tolist()}
    feat["settle"] = st_gain

    # --- level steps: attack / release
    steps = {}
    for s in segs:
        if s["type"] == "step":
            x, y = P(s).sum(1), R(s).sum(1)
            g = env_db(y) - env_db(x); t = np.arange(len(g)) * 0.01
            gs = np.convolve(g, np.ones(5) / 5, mode="same")
            up = (t >= s["t_up"]) & (t < s["t_down"]); dn = t >= s["t_down"]
            ta, da = time_to(gs[up], t[up] - s["t_up"])
            tr, dr = time_to(gs[dn], t[dn] - s["t_down"])
            steps[s["name"]] = {"attack_s": ta, "attack_delta_db": da, "release_s": tr, "release_delta_db": dr,
                                "gain_lo_db": float(np.median(gs[(t > 1.5) & (t < s["t_up"])])),
                                "gain_hi_db": float(np.median(gs[(t > s["t_down"] - 1) & (t < s["t_down"])])),
                                "gain_curve": gs[::5].round(2).tolist()}
    feat["steps"] = steps

    # --- speech
    sp = {}
    for s in segs:
        if s["type"] == "speech":
            x, y = P(s).sum(1), R(s).sum(1)
            sp[s["name"]] = {"gain_db": rms_db(y) - rms_db(x), "band_gain": (band_rms_db(y) - band_rms_db(x)).tolist()}
    if "speech_only" in sp and "ssn" in sp:
        sp["dialog_effect"] = (np.array(sp["speech_only"]["band_gain"]) - np.array(sp["ssn"]["band_gain"])).tolist()
    feat["speech"] = sp

    # --- stereo correlation
    co = {}
    for s in segs:
        if s["type"] == "corr":
            x, y = P(s), R(s)
            mi, si = (x[:, 0] + x[:, 1]) / 2, (x[:, 0] - x[:, 1]) / 2
            mo, so = (y[:, 0] + y[:, 1]) / 2, (y[:, 0] - y[:, 1]) / 2
            co[s["name"]] = {"rho_out": float(np.corrcoef(y[:, 0], y[:, 1])[0, 1]),
                             "mid_gain": (band_rms_db(mo) - band_rms_db(mi)).tolist(),
                             "side_gain": (band_rms_db(so) - band_rms_db(si)).tolist() if s["rho"] < 1 else None,
                             "L_gain_db": rms_db(y[:, 0]) - rms_db(x[:, 0])}
    feat["corr"] = co

    # --- low tones: harmonics
    tn = {}
    for s in segs:
        if s["type"] == "tone":
            y = R(s)[int(0.3 * FS): -int(0.1 * FS), 0]
            Y = np.abs(np.fft.rfft(y * np.hanning(len(y)))); f = np.fft.rfftfreq(len(y), 1 / FS)
            def amp(fr):
                m = (f > fr * 0.97) & (f < fr * 1.03)
                return 20 * np.log10(Y[m].max() + 1e-12) if m.any() else -200
            a1 = amp(s["freq"])
            tn[s["name"]] = {"fund_gain_db": rms_db(y) - (s["level_db"] - 3.01),
                             "h_rel_db": [amp(k * s["freq"]) - a1 for k in (2, 3, 4, 5)]}
    feat["tones"] = tn
    (ROOT / label / "features.json").write_text(json.dumps(feat), encoding="utf-8")
    return feat


def brief(f):
    print(f"\n=== {f['label']} (latency {f['lag']} samples)")
    print("  Gain vs sweep level (dB) @ 50/100/300/1k/3k/10k Hz:")
    for L in f["levels"]:
        print(f"    {L:4d} dBFS: " + " ".join(f"{v:6.1f}" for v in f["level_gain"][str(L)]))
    for k, s in f["steps"].items():
        print(f"  {k}: gain low {s['gain_lo_db']:+.1f} / high {s['gain_hi_db']:+.1f} dB, "
              f"attack {s['attack_s']:.2f} s ({s['attack_delta_db']:+.1f} dB), release {s['release_s']:.2f} s ({s['release_delta_db']:+.1f} dB)")
    sp = f["speech"]
    if "dialog_effect" in sp:
        de = np.array(sp["dialog_effect"]); o = np.array(f["oct3"])
        print("  Dialog (speech − speech-shaped noise) dB @250/500/1k/2k/4k: "
              + " ".join(f"{de[np.argmin(np.abs(o-x))]:+.1f}" for x in (250, 500, 1000, 2000, 4000)))
        print(f"  Bed ducking while speech is present: {sp['speech_bed']['gain_db'] - sp['bed_only']['gain_db']:+.1f} dB (broadband)")
    print("  Output correlation: " + ", ".join(f"{k}→{v['rho_out']:+.2f}" for k, v in f["corr"].items()))
    print("  Low tones: " + ", ".join(f"{k.split('_')[1]}Hz {v['fund_gain_db']:+.1f}dB H2 {v['h_rel_db'][0]:.0f}"
                                     for k, v in f["tones"].items()))


if __name__ == "__main__":
    labels = sys.argv[1:] or sorted(p.name for p in ROOT.iterdir() if (p / "rec_1.wav").exists())
    for l in labels:
        brief(analyze(l))
