# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["numpy", "scipy", "soundfile", "matplotlib"]
# ///
"""Summarise all measured phase-1 states: summary table, IEQ vs. the Dolby tuning XML, overview plot.

uv run summary.py [--xml PATH]

The IEQ section needs the proprietary Dolby tuning XML (not in this repo; copy it with
tools/extract-windows-files.ps1). Without it that section is skipped.
"""
import argparse
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from analyze import ROOT, FREQS, analyze_label, at

DEFAULT_XML = (Path.home() / "Desktop" / "linux-migration-backup" / "dolby"
               / "DEV_0285_SUBSYS_10431024_PCI_SUBSYS_10241043.xml")
ap = argparse.ArgumentParser(description="Summarise phase-1 measurements.")
ap.add_argument("--xml", type=Path, default=DEFAULT_XML,
                help="Dolby DAX3 tuning XML for this codec (default: %(default)s)")
XML = ap.parse_args().xml
F = [31, 63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]

labels = sorted(p.name for p in ROOT.iterdir() if p.is_dir() and (p / "meta.json").exists()
                and not p.name.endswith("_muted"))
res = {l: analyze_label(l) for l in labels}

print("State                   gain  null  rep  | L→L (dB) at  " + " ".join(f"{f:>5}" for f in F) + " | L→R@125 L→R@4k")
summary = {}
for l, r in res.items():
    reps = r["reps"]; t = reps[0]["tf"]
    rep_dev = max((np.nanmax(np.abs(x["tf"]["L→L"] - t["L→L"])) for x in reps[1:]), default=0.0)
    row = [at(t["L→L"], f) for f in F]
    summary[l] = {"gain_db": reps[0]["gain_db"], "null_db": reps[0]["null_db"], "repeat_db": rep_dev,
                  "LL": row, "LR_125": at(t["L→R"], 125), "LR_4k": at(t["L→R"], 4000)}
    print(f"{l:22} {reps[0]['gain_db']:+5.1f} {reps[0]['null_db']:5.1f} {rep_dev:4.2f} | "
          + "              " + " ".join(f"{v:5.1f}" for v in row)
          + f" | {at(t['L→R'],125):6.1f} {at(t['L→R'],4000):6.1f}")

# ---- IEQ: compare the measured shape with the target curves in the XML
ieq_rows = {}
if XML.is_file():
    root = ET.parse(XML).getroot()
    const = root.find("constant")
    bf = np.array([float(x) for x in const.find("band_20_freq").get("fs_48000").split(",")])
    targets = {k: np.array([float(x) for x in const.find(f"ieq_{k}").get("target").split(",")]) / 16
               for k in ("detailed", "balanced", "warm")}
else:
    print(f"\nDolby tuning XML not found ({XML}); skipping the IEQ section.\n"
          "Copy it with tools/extract-windows-files.ps1 and pass --xml PATH.")
    targets = None
print("\nIEQ: shape correlation (measured − IEQ off) with the XML targets, on the 20 Dolby bands")
for prof in ("music", "movie", "game") if targets is not None else ():
    base = f"{prof}_off"
    if base not in res:
        continue
    for k in ("detailed", "balanced", "warm"):
        lab = f"{prof}_{k}"
        if lab not in res:
            continue
        d = res[lab]["reps"][0]["tf"]["L+R→L"] - res[base]["reps"][0]["tf"]["L+R→L"]
        meas = np.array([at(d, f) for f in bf])
        corr = {kk: float(np.corrcoef(meas[1:-1], tt[1:-1])[0, 1]) for kk, tt in targets.items()}
        best = max(corr, key=corr.get)
        ieq_rows[lab] = {"corr": corr, "range_db": float(meas.max() - meas.min())}
        print(f"  {lab:18} best match: ieq_{best:9} r={corr[best]:.2f}  "
              f"(detailed {corr['detailed']:.2f} / balanced {corr['balanced']:.2f} / warm {corr['warm']:.2f}),"
              f" range {meas.max()-meas.min():.1f} dB")

(ROOT / "summary.json").write_text(json.dumps({"states": summary, "ieq": ieq_rows}, indent=2, ensure_ascii=False),
                                   encoding="utf-8")

# ---- Overview plot: L+R→L of every state
groups = [("Main profiles", ["off", "dynamic", "voice", "game_perf"]),
          ("Music × IEQ", [l for l in labels if l.startswith("music_")]),
          ("Movie × IEQ", [l for l in labels if l.startswith("movie_")]),
          ("Game (Perf off) × IEQ", [l for l in labels if l.startswith("game_") and l != "game_perf"]),
          ("Custom 1: virtualizer/leveler", [l for l in labels if l.startswith("custom_")]),
          ("Crossfeed L→R", ["dynamic", "movie_off", "game_perf", "custom_virt1_lev0", "music_off"])]
fig, axs = plt.subplots(3, 2, figsize=(14, 12), sharex=True)
for ax, (title, ls) in zip(axs.flat, groups):
    key = "L→R" if "Crossfeed" in title else "L+R→L"
    for l in ls:
        if l in res:
            ax.semilogx(FREQS, res[l]["reps"][0]["tf"][key], lw=1.3, label=l)
    ax.set_title(f"{title}  ({key})"); ax.grid(True, which="both", alpha=.3); ax.legend(fontsize=7)
    ax.set_ylim((-60, 15) if key == "L→R" else (-15, 15))
for ax in axs[-1]:
    ax.set_xlabel("Hz")
fig.suptitle("Dolby Atmos (GA403W): response measured via WASAPI loopback, sweep −20 dBFS")
fig.tight_layout()
out = ROOT / "plots" / "overview.png"
out.parent.mkdir(exist_ok=True)
fig.savefig(out, dpi=110)
print(f"\nPlot: {out.relative_to(ROOT.parent)}")
