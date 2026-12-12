# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["numpy", "scipy", "soundfile", "matplotlib"]
# ///
"""Analyse phase-1 loopback recordings (data/<label>/rec_*.wav).

uv run analyze.py off            -> check one state (null test against the played signal, repeatability)
uv run analyze.py off music      -> compare two states, writes data/plots/off__music.png
"""
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import fftconvolve

ROOT = Path(__file__).parent / "data"
PRE, POST = 2048, 48000           # IR window around the peak (samples)
FREQS = np.geomspace(20, 20000, 400)
TABLE_F = [31, 63, 125, 250, 500, 1000, 2000, 4000, 8000, 12000, 16000]
PATHS = [("both", 0, "L+R→L"), ("both", 1, "L+R→R"), ("left", 0, "L→L"), ("left", 1, "L→R"),
         ("right", 1, "R→R"), ("right", 0, "R→L")]


def inverse_sweep(meta, fs):
    n = int(meta["sweep_s"] * fs)
    t = np.arange(n) / fs
    r = np.log(meta["f2"] / meta["f1"])
    s = np.sin(2 * np.pi * meta["f1"] * meta["sweep_s"] / r * (np.exp(t * r / meta["sweep_s"]) - 1))
    nf = int(0.05 * fs)
    s[:nf] *= np.sin(np.linspace(0, np.pi / 2, nf)) ** 2
    s[-nf:] *= np.cos(np.linspace(0, np.pi / 2, nf)) ** 2
    inv = s[::-1] * np.exp(-t * r / meta["sweep_s"])
    # normalise at mid band (1 kHz) so that an "identity" system reads ≈ 0 dB
    H = np.fft.rfft(fftconvolve(s, inv), 1 << 20)
    k = int(1000 / fs * (1 << 20))
    return inv / np.abs(H[k]) * 10 ** (-meta["level_db"] / 20)


def align(rec, played, fs):
    a, b = rec.sum(1), played.sum(1)
    c = fftconvolve(a, b[::-1], mode="full")
    lag = int(np.argmax(np.abs(c))) - (len(b) - 1)
    return lag


def smooth_mag(ir, fs, frac=12):
    n = 1 << 18
    H = np.abs(np.fft.rfft(ir, n))
    f = np.fft.rfftfreq(n, 1 / fs)
    out = []
    for fc in FREQS:
        lo, hi = fc * 2 ** (-1 / (2 * frac)), fc * 2 ** (1 / (2 * frac))
        m = (f >= lo) & (f <= hi)
        out.append(np.sqrt(np.mean(H[m] ** 2)) if m.any() else np.nan)
    return 20 * np.log10(np.array(out) + 1e-12)


def analyze_label(label):
    d = ROOT / label
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    fs = meta["fs"]
    played, _ = sf.read(ROOT / "played.wav", dtype="float64")
    inv = inverse_sweep(meta, fs)
    reps = sorted(d.glob("rec_*.wav"))
    res = {"meta": meta, "reps": []}
    for rp in reps:
        rec, _ = sf.read(rp, dtype="float64")
        rec = rec[:, :2]
        lag = align(rec, played, fs)
        # null test: rec vs played (latency-aligned), least-squares gain
        seg = rec[max(lag, 0): max(lag, 0) + len(played)]
        pl = played[: len(seg)]
        g = np.sum(seg * pl) / np.sum(pl * pl)
        resid = 20 * np.log10(np.sqrt(np.mean((seg - g * pl) ** 2)) / np.sqrt(np.mean((g * pl) ** 2)) + 1e-15)
        tf = {}
        for sname, ch, key in PATHS:
            s = next(x for x in meta["segments"] if x["name"] == sname)
            st = s["start"] + lag
            x = rec[st: st + s["len"] + POST, ch]
            full = fftconvolve(x, inv)
            pk = s["len"] - 1
            ir = full[pk - PRE: pk + POST]
            tf[key] = smooth_mag(ir, fs)
        res["reps"].append({"file": rp.name, "lag": lag, "gain_db": 20 * np.log10(abs(g) + 1e-15),
                            "null_db": resid, "tf": tf,
                            "peak_dbfs": 20 * np.log10(np.abs(rec).max() + 1e-15)})
    return res


def at(curve, f):
    return float(np.interp(np.log(f), np.log(FREQS), curve))


def report(res):
    m = res["meta"]
    print(f"\n=== {m['label']}  ({m['time']}, {len(res['reps'])} reps, sweep {m['level_db']} dBFS)")
    for r in res["reps"]:
        print(f"  {r['file']}: latency {r['lag']} samples, gain {r['gain_db']:+.2f} dB, "
              f"null-test {r['null_db']:+.1f} dB, peak {r['peak_dbfs']:.1f} dBFS")
    tf0 = res["reps"][0]["tf"]
    if len(res["reps"]) > 1:
        dev = max(np.nanmax(np.abs(r["tf"][k] - tf0[k])) for r in res["reps"][1:] for k in tf0
                  if k in ("L→L", "R→R", "L+R→L", "L+R→R"))
        print(f"  Repeatability (max deviation between reps, main paths): {dev:.2f} dB")
    print("  Response (dB), rep 1:")
    print("   " + "".join(f"{f:>7}" for f in ["Hz"] + TABLE_F))
    for k, c in tf0.items():
        print("   " + f"{k:>7}" + "".join(f"{at(c, f):7.1f}" for f in TABLE_F))


def compare(a, b):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ta, tb = a["reps"][0]["tf"], b["reps"][0]["tf"]
    la, lb = a["meta"]["label"], b["meta"]["label"]
    print(f"\n=== Difference {lb} − {la} (dB)")
    print("   " + "".join(f"{f:>7}" for f in ["Hz"] + TABLE_F))
    for k in ta:
        d = tb[k] - ta[k]
        print("   " + f"{k:>7}" + "".join(f"{at(d, f):7.1f}" for f in TABLE_F))
    main = ["L→L", "R→R", "L+R→L", "L+R→R"]
    mx = max(np.nanmax(np.abs(tb[k] - ta[k])) for k in main)
    print(f"  Max deviation on main paths: {mx:.2f} dB")
    fig, ax = plt.subplots(2, 1, figsize=(11, 8), sharex=True)
    for k in ta:
        ax[0].semilogx(FREQS, ta[k], "--", lw=1, label=f"{la} {k}")
        ax[0].semilogx(FREQS, tb[k], lw=1.4, label=f"{lb} {k}")
        ax[1].semilogx(FREQS, tb[k] - ta[k], lw=1.4, label=k)
    ax[0].set_ylabel("dB (relative to played signal)"); ax[0].legend(ncol=4, fontsize=7); ax[0].grid(True, which="both", alpha=.3)
    ax[1].set_ylabel(f"{lb} − {la} (dB)"); ax[1].set_xlabel("Hz"); ax[1].legend(ncol=6, fontsize=8)
    ax[1].grid(True, which="both", alpha=.3)
    fig.suptitle(f"WASAPI loopback: {la} vs {lb}")
    out = ROOT / "plots" / f"{la}__{lb}.png"
    out.parent.mkdir(exist_ok=True)
    fig.tight_layout(); fig.savefig(out, dpi=110)
    print(f"  Plot: {out.relative_to(ROOT.parent)}")
    return mx


if __name__ == "__main__":
    labels = sys.argv[1:]
    results = [analyze_label(l) for l in labels]
    for r in results:
        report(r)
    if len(results) == 2:
        compare(*results)
