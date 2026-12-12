# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["numpy", "matplotlib"]
# ///
"""Summarise features.json of every phase-2 state → table + data2/summary2.json + data2/plots/levels.png."""
import json
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).parent / "data2"
F = {l.parent.name: json.loads(l.read_text(encoding="utf-8")) for l in sorted(ROOT.glob("*/features.json"))}
oct3 = np.array(next(iter(F.values()))["oct3"])
o = lambda f: int(np.argmin(np.abs(oct3 - f)))

print("Gain @1 kHz vs input level (dBFS)        | level step −40↔−16       | dialog       | stereo  | bass")
print(f"{'state':20}" + "".join(f"{L:>6}" for L in (-60, -40, -24, -12, -6, -1))
      + " | attack release  Δhi | DE@2k duck | ρ(0)→   | H2 max")
rows = {}
for k, f in F.items():
    g = [f["level_gain"][str(L)][3] for L in (-60, -40, -24, -12, -6, -1)]
    st = f["steps"]["step_40_16"]
    sp = f["speech"]
    de = sp["dialog_effect"][o(2000)]
    duck = sp["speech_bed"]["gain_db"] - sp["bed_only"]["gain_db"]
    rho0 = f["corr"]["corr_+0.0"]["rho_out"]
    h2 = max(v["h_rel_db"][0] for v in f["tones"].values())
    rows[k] = dict(gain_1k=g, attack_s=st["attack_s"], release_s=st["release_s"],
                   hi_minus_lo_db=st["gain_hi_db"] - st["gain_lo_db"], dialog_2k_db=de, duck_db=duck, rho0_out=rho0, h2_max_db=h2)
    print(f"{k:20}" + "".join(f"{v:6.1f}" for v in g)
          + f" | {st['attack_s']:6.2f} {st['release_s']:7.2f} {st['gain_hi_db']-st['gain_lo_db']:+5.1f}"
          + f" | {de:+5.1f} {duck:+5.1f} | {rho0:+.2f}  | {h2:6.0f}")
(ROOT / "summary2.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")

fig, axs = plt.subplots(1, 2, figsize=(14, 5.5))
for k, f in F.items():
    L = f["levels"]
    axs[0].plot(L, [f["level_gain"][str(x)][3] for x in L], marker="o", ms=3, label=k)
    axs[1].plot(L, [x + f["level_gain"][str(x)][3] for x in L], lw=1)
axs[0].set_title("Gain @1 kHz vs input level"); axs[0].set_xlabel("sweep level (dBFS)"); axs[0].set_ylabel("dB")
axs[1].plot([-60, 0], [-60, 0], "k--", lw=.8)
axs[1].set_title("Output vs input level @1 kHz (compression curve)"); axs[1].set_xlabel("input (dBFS)"); axs[1].set_ylabel("output (dBFS)")
for a in axs:
    a.grid(alpha=.3)
axs[0].legend(fontsize=6, ncol=2)
fig.tight_layout()
(ROOT / "plots").mkdir(exist_ok=True)
fig.savefig(ROOT / "plots" / "levels.png", dpi=110)
print(f"\nPlot: {(ROOT / 'plots' / 'levels.png').relative_to(ROOT.parent)}")
