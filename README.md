English | [Tiếng Việt](README.vi.md)

# Zephyrus G14 (GA403WM) → Linux migration research

Research, scripts and measurement data for moving an **ASUS ROG Zephyrus G14 2025 (GA403WM)** from Windows to Linux
with the **Umbriel** Wayland compositor and the **Noctalia** desktop shell, without losing the OEM extras that kept it on Windows:

- **Dolby Atmos speaker processing** → measured as a black box on Windows, to be rebuilt with PipeWire `filter-chain`.
- **Display colour profiles** (factory ICC / GameVisual) → ICC on Linux.
- **Face unlock** (IR camera) → Howdy.

The core of this repo is a full **loopback measurement of Dolby Atmos (DAX3) on the laptop speakers**:
19 profile/variant states, measured without a microphone (WASAPI loopback, speakers muted), so the data is free of room noise.

## Hardware

| Part | Detail |
|---|---|
| Laptop | ASUS ROG Zephyrus G14 2025, GA403WM |
| CPU / iGPU | AMD Ryzen AI 9 HX 370 / Radeon 890M |
| dGPU | NVIDIA RTX 5060 Laptop |
| Display | Samsung OLED (SDC419C) |
| Audio codec | Realtek ALC285 (`HDAUDIO DEV_0285 SUBSYS_10431024`) |
| Speaker amps | 2× Cirrus Logic CS35L56 |
| IR camera | USB `13d3:52ba` |

## Repository layout

```
docs/
  migration-plan.md            Overall Windows → Umbriel + Noctalia plan (Dolby, ICC, Howdy, software)
  dolby-measurement-plan.md    How Dolby Atmos is measured and how it will be rebuilt on Linux
  dolby-results.md             Measured results, reproduction steps, deferred work
dolby-capture/
  measure.py                   Play a test signal and record the Dolby output via WASAPI loopback
  gen_program.py               Build the phase-2 test program (sweeps, level steps, speech, stereo, tones)
  analyze.py / summary.py      Phase 1 analysis (impulse responses, IEQ, virtualizer)
  analyze2.py / summary2.py    Phase 2 analysis (leveler curve, attack/release, dialog enhancer, stereo, bass)
  ieq_check.py                 Compare measured IEQ against the Dolby tuning XML targets
  mute.ps1 / caffeine.ps1      Mute/volume control and keep-awake helpers for long runs
  data/                        Phase 1: per-state meta.json, plots, summary.json
  data2/                       Phase 2: per-state features.json, plots, summary2.json, test program description
tools/
  backup-before-migration.ps1  Back up ICC profiles and hardware info before wiping Windows
  extract-windows-files.ps1    Copy YOUR OWN Dolby tuning XML and Cirrus amp tuning (not redistributed here)
```

## Raw recordings

The `.wav` recordings (about 1.6 GB, 32-bit float, 48 kHz) are not stored in git.
Download them from the [Releases page](../../releases) and unzip them **at the repository root**; the archives
contain `dolby-capture/data/...` and `dolby-capture/data2/...` paths so the files land next to their `meta.json`.

## Key findings (so far)

| Block | What Dolby does on this laptop |
|---|---|
| Volume leveler | Very strong upward compression on Movie/Game/Custom: +23…+26 dB at −40 dBFS, +6…+7 dB at −12 dBFS. Dynamic is mild (+4.5 dB at −40 dBFS). Music/Voice barely compress. Very quiet input (−60 dBFS) is lifted less (expander, no noise pumping). |
| Peak limiter | Present in every profile: −3…−4.6 dB at −1 dBFS input, output capped at 0 dBFS. |
| Leveler timing | Attack usually < 0.1 s, release ≈ 0.45–0.7 s. |
| Intelligent EQ | Detailed/Balanced/Warm match the targets in the Dolby tuning XML (r = 0.90–0.95). |
| Virtualizer | Widens with out-of-phase crossfeed below ≈5.5 kHz; uncorrelated input comes out at ρ ≈ −0.5…−0.7. Off in Music/Voice. |
| Dialog enhancer | +1.3…+3 dB at 2 kHz for speech (Voice/Dynamic/Custom). |
| Virtual bass | Not used by any profile. |
| Speaker tuning | Not in Dolby: it lives in the Cirrus CS35L56 amp firmware/tuning. |

Details and full tables: [docs/dolby-results.md](docs/dolby-results.md).
Priority for the Linux rebuild: **Dynamic** (default) and **Game with Performance mode ON** (gaming).

## Reproducing the measurements

Requirements: Windows with Dolby Access, [uv](https://docs.astral.sh/uv/), the default output set to the laptop speakers.
Python dependencies are declared inline in each script (PEP 723), so `uv` installs them automatically.

```powershell
cd dolby-capture
.\mute.ps1 on                      # speakers muted: loopback still captures the full Dolby output
uv run --python 3.12 gen_program.py
# select a profile in Dolby Access, then:
uv run --python 3.12 measure.py --program data2\program2.wav --label dynamic --reps 1
uv run --python 3.12 analyze2.py dynamic
uv run --python 3.12 summary2.py
```

Keep every other sound off while recording (notifications, browser, music): loopback captures everything that plays.

## Deferred / help wanted

These are known gaps. Contributions, especially measurements from other ASUS models, are welcome. See the
[issues labelled `help wanted`](../../issues?q=is%3Aissue+label%3A%22help+wanted%22).

The owner has moved this laptop to Linux, so items marked **needs Windows** can only be done by someone whose G14 still runs Windows with Dolby Access
([`needs-windows` issues](../../issues?q=is%3Aissue+label%3Aneeds-windows)).

- **System volume above 64 %** (needs Windows, low priority, [#1](../../issues/1)): 20 % and 64 % are identical, 100 % cuts 250–500 Hz by ~1.3–1.8 dB (Dynamic). Where does it start, and does it apply to other profiles?
- **Custom EQ slider mapping** (needs Windows, [#2](../../issues/2)): Custom 1–3, dB per slider step, band centres, linearity.
- **Headphone output** (needs Windows, [#3](../../issues/3)): Dolby Atmos for Headphones.
- **Re-check outliers** (needs Windows, [#4](../../issues/4)): attack time of `movie_off` (1.54 s) and `game_perf` (0.76 s).
- **5.1/7.1**: not measurable, the speaker endpoint is 2-channel.
- **Linux rebuild**: PipeWire filter-chain presets, WirePlumber profile switching, Noctalia plugin.

## Contributing

- Open an issue describing the model, codec `SUBSYS` id, Dolby Access version and the states you measured.
- Do not upload proprietary files (Dolby tuning XML, Cirrus firmware). Derived measurements are fine.
- Measurements must use loopback, not a microphone, so they stay comparable.

## License

Code: [MIT](LICENSE). Documentation and measurement data: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Not affiliated with Dolby Laboratories, ASUS or Cirrus Logic. Dolby, Dolby Atmos and Dolby Vision are trademarks of Dolby Laboratories.
