# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["numpy", "scipy", "soundfile", "matplotlib"]
# ///
"""Compare measured IEQ differences (phase 1) with the ieq_* target curves in the Dolby DAX3 tuning XML.

For each profile (music/movie/game) and each pair of IEQ presets, fits the measured L+R→L difference
to the XML target difference on the 20 Dolby bands and prints correlation, scale and residual.

The tuning XML is proprietary and not part of this repo. Copy it from your own Windows install with
tools/extract-windows-files.ps1, then:

    uv run ieq_check.py [--xml PATH]
"""
import argparse
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

from analyze import analyze_label, at

DEFAULT_XML = (Path.home() / "Desktop" / "linux-migration-backup" / "dolby"
               / "DEV_0285_SUBSYS_10431024_PCI_SUBSYS_10241043.xml")

ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
ap.add_argument("--xml", type=Path, default=DEFAULT_XML,
                help="Dolby DAX3 tuning XML for this codec (default: %(default)s)")
XML = ap.parse_args().xml
if not XML.is_file():
    sys.exit(f"Dolby tuning XML not found: {XML}\n"
             "It is proprietary and not shipped with this repo. Run tools/extract-windows-files.ps1 on the "
             "Windows install of the laptop to copy it, then pass its path with --xml.")

c = ET.parse(XML).getroot().find("constant")
bf = np.array([float(x) for x in c.find("band_20_freq").get("fs_48000").split(",")])
T = {k: np.array([float(x) for x in c.find(f"ieq_{k}").get("target").split(",")])/16 for k in ("detailed","balanced","warm")}
for prof in ("music","movie","game"):
    r = {k: analyze_label(f"{prof}_{k}")["reps"][0]["tf"]["L+R->L".replace("->","→")] for k in T}
    for a,b in (("detailed","balanced"),("warm","balanced"),("detailed","warm")):
        m = np.array([at(r[a]-r[b], f) for f in bf])[1:-1]
        t = (T[a]-T[b])[1:-1]
        k = np.dot(m,t)/np.dot(t,t)
        print(f"{prof:6} {a:8}-{b:8} r={np.corrcoef(m,t)[0,1]:.2f}  scale={k:.2f}  rms_err_after_scale={np.sqrt(np.mean((m-k*t)**2)):.2f} dB")
