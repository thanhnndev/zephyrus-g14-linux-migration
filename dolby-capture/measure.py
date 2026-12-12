# /// script
# requires-python = ">=3.11,<3.13"
# dependencies = ["numpy", "scipy", "soundfile", "pyaudiowpatch"]
# ///
"""Play a log sweep (or a program file) on the default speaker while recording the WASAPI loopback of that same endpoint.

Usage:   uv run measure.py --label off --reps 3
         uv run measure.py --label dynamic --reps 1 --program data2/program2.wav
Output:  data/<label>/rec_<n>.wav, data/played.wav, data/<label>/meta.json
         (with --program: <program dir>/<label>/...)
"""
import argparse
import json
import threading
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pyaudiowpatch as pyaudio
import soundfile as sf

ROOT = Path(__file__).parent / "data"
F1, F2, SWEEP_S, GAP_S, FADE_S = 20.0, 20000.0, 5.0, 1.5, 0.05


def make_sweep(fs):
    n = int(SWEEP_S * fs)
    t = np.arange(n) / fs
    r = np.log(F2 / F1)
    s = np.sin(2 * np.pi * F1 * SWEEP_S / r * (np.exp(t * r / SWEEP_S) - 1))
    nf = int(FADE_S * fs)
    s[:nf] *= np.sin(np.linspace(0, np.pi / 2, nf)) ** 2
    s[-nf:] *= np.cos(np.linspace(0, np.pi / 2, nf)) ** 2
    return s


def make_program(fs, level_db):
    """Sequence: silence | sweep L+R | silence | sweep L only | silence | sweep R only | silence."""
    sw = make_sweep(fs) * 10 ** (level_db / 20)
    gap = np.zeros(int(GAP_S * fs))
    segs, parts, pos = [], [np.zeros((len(gap), 2))], len(gap)
    for name, gl, gr in (("both", 1, 1), ("left", 1, 0), ("right", 0, 1)):
        parts.append(np.stack([sw * gl, sw * gr], axis=1))
        segs.append({"name": name, "start": pos, "len": len(sw)})
        pos += len(sw)
        parts.append(np.zeros((len(gap), 2)))
        pos += len(gap)
    return np.concatenate(parts).astype(np.float32), segs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True, help="name of the Dolby state, e.g. off/music/dynamic")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--level", type=float, default=-20.0, help="sweep level, dBFS")
    ap.add_argument("--mic", action="store_true", help="record from the default microphone instead of loopback (acoustic measurement)")
    ap.add_argument("--program", help="existing program .wav (with a .json of the same name); results are saved next to it")
    a = ap.parse_args()

    p = pyaudio.PyAudio()
    wasapi = p.get_host_api_info_by_type(pyaudio.paWASAPI)
    out_dev = p.get_device_info_by_index(wasapi["defaultOutputDevice"])
    lb_dev = (p.get_device_info_by_index(wasapi["defaultInputDevice"]) if a.mic
              else p.get_default_wasapi_loopback())
    fs = int(out_dev["defaultSampleRate"])
    out_ch = int(out_dev["maxOutputChannels"])
    lb_ch = int(lb_dev["maxInputChannels"])
    print(f"Output : {out_dev['name']}  ({fs} Hz, {out_ch} ch)")
    print(f"Loopback: {lb_dev['name']}  ({int(lb_dev['defaultSampleRate'])} Hz, {lb_ch} ch)")
    if "Realtek" not in out_dev["name"]:
        print("!! The default output device is not the Realtek speaker. Stopping.")
        return

    root = ROOT
    if a.program:
        prog_path = Path(a.program)
        prog = sf.read(prog_path, dtype="float32")[0]
        segs = json.loads(prog_path.with_suffix(".json").read_text(encoding="utf-8"))["segments"]
        root = prog_path.parent
    else:
        prog, segs = make_program(fs, a.level)
        ROOT.mkdir(exist_ok=True)
        sf.write(ROOT / "played.wav", prog[:, :2], fs, subtype="FLOAT")
    if out_ch > 2:
        prog = np.pad(prog, ((0, 0), (0, out_ch - 2)))
    outdir = root / a.label
    outdir.mkdir(parents=True, exist_ok=True)

    block = 1024
    for rep in range(1, a.reps + 1):
        chunks = []

        def on_in(in_data, n, t_info, status):
            chunks.append(np.frombuffer(in_data, dtype=np.float32).copy())
            return (None, pyaudio.paContinue)

        lb = p.open(format=pyaudio.paFloat32, channels=lb_ch, rate=int(lb_dev["defaultSampleRate"]),
                    input=True, input_device_index=lb_dev["index"], frames_per_buffer=block,
                    stream_callback=on_in)
        out = p.open(format=pyaudio.paFloat32, channels=out_ch, rate=fs, output=True,
                     output_device_index=out_dev["index"], frames_per_buffer=block)
        lb.start_stream()
        time.sleep(0.3)
        data = np.ascontiguousarray(prog, dtype=np.float32)
        t0 = time.time()
        for i in range(0, len(data), block):
            out.write(data[i:i + block].tobytes())
            if i % (30 * fs) < block:
                print(f"    {i/fs:6.0f}/{len(data)/fs:.0f} s (wall clock {time.time()-t0:.0f} s)", flush=True)
        out.write(np.zeros((int(0.8 * fs), out_ch), np.float32).tobytes())
        lb.stop_stream(); lb.close(); out.stop_stream(); out.close()
        r = np.concatenate(chunks).reshape(-1, lb_ch)
        sf.write(outdir / f"rec_{rep}.wav", r, int(lb_dev["defaultSampleRate"]), subtype="FLOAT")
        print(f"  rep {rep}: {len(r)/fs:.1f} s, peak {20*np.log10(np.abs(r).max()+1e-12):.1f} dBFS")
        time.sleep(0.5)

    meta = {"label": a.label, "fs": fs, "level_db": a.level, "segments": segs,
            "f1": F1, "f2": F2, "sweep_s": SWEEP_S, "output": out_dev["name"],
            "loopback": lb_dev["name"], "time": datetime.now().isoformat(timespec="seconds")}
    (outdir / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    p.terminate()


if __name__ == "__main__":
    main()
