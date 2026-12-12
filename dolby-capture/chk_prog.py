# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["numpy", "soundfile"]
# ///
"""Print peak and RMS level (dBFS) of every block in data2/program2.wav (sanity check after gen_program.py)."""
import json, numpy as np, soundfile as sf
from pathlib import Path
D = Path(__file__).parent / "data2"
x, fs = sf.read(D / "program2.wav"); m = json.loads((D / "program2.json").read_text(encoding="utf-8"))
for s in m["segments"]:
    seg = x[s["start"]:s["start"]+s["len"]]
    print(f'{s["name"]:14} peak {20*np.log10(np.abs(seg).max()+1e-12):6.1f}  rms {20*np.log10(np.sqrt(np.mean(seg**2))+1e-12):6.1f}')
