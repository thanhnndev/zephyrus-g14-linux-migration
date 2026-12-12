English | [Tiếng Việt](dolby-results.vi.md)

# Dolby Atmos (DAX3) measurement results on the G14 GA403WM speakers

This document summarises the measurements of Windows' Dolby Atmos (DAX3) speaker processing on the ASUS ROG Zephyrus G14
(GA403WM, Realtek ALC285 + 2x Cirrus CS35L56 amps), taken in order to rebuild it on Linux with a PipeWire filter-chain.
Full measurement plan: [dolby-measurement-plan.md](dolby-measurement-plan.md).
Background on the OS migration: [migration-plan.md](migration-plan.md).

- **Phase 1** (impulse responses, 19 states): done 2026-12-11.
- **Phase 2** (level series, leveler attack/release, dialog enhancer, stereo correlation, virtual bass,
  19 states): done 2026-12-12.

---

## 1. Measurement setup

- **Capture path: WASAPI loopback of "Speakers (Realtek)"**, 48 kHz float32. No microphone.
  - Dolby OFF: the recording matches the played signal (null −66.8 dB, gain 0.00 dB) → the loopback is clean.
  - Dolby ON: EQ, virtualizer and leveler are all visible → the loopback taps the signal **after** Dolby.
  - Muting the speakers does not change the result (0.01 dB difference) → every measurement runs with the **speakers muted**, in silence.
- **System volume: 64%** for all measurements (see section 7 on volume dependence).
- **Python** is run via `uv run --python 3.12` (scripts declare their dependencies inline; `uv` installs them).
- Dolby profiles were switched by hand or by an AI agent driving Dolby Access (computer use), see the [Appendix](#appendix-dolby-access-ui-coordinates).
- Scripts live in [`dolby-capture/`](../dolby-capture/):

| Script | Purpose |
|---|---|
| [`measure.py`](../dolby-capture/measure.py) | Play a signal on the default speakers while recording the loopback |
| [`analyze.py`](../dolby-capture/analyze.py) | Phase 1: null test, repeatability, compare two states |
| [`summary.py`](../dolby-capture/summary.py) | Phase 1: summary table, IEQ vs. tuning XML, `data/plots/overview.png` |
| [`ieq_check.py`](../dolby-capture/ieq_check.py) | Phase 1: dedicated IEQ check against the XML |
| [`gen_program.py`](../dolby-capture/gen_program.py) | Phase 2: generate the test program `data2/program2.wav` + `.json` |
| [`analyze2.py`](../dolby-capture/analyze2.py) | Phase 2: extract features → `data2/<state>/features.json` |
| [`summary2.py`](../dolby-capture/summary2.py) | Phase 2: summary table → `data2/summary2.json`, `data2/plots/levels.png` |
| [`mute.ps1`](../dolby-capture/mute.ps1) | `on` / `off` / `status` / `vol N`: mute the speakers, set system volume |
| [`caffeine.ps1`](../dolby-capture/caffeine.ps1) | Keep the display and system awake during measurements |

### Data
- `dolby-capture/data/`: phase 1 (`<state>/meta.json`, `summary.json`, `plots/`).
- `dolby-capture/data2/`: phase 2 (`<state>/features.json`, `analysis_brief.txt`, `summary2.json`, `plots/`).
- **The raw `.wav` recordings are not in git**: see the Releases page of this repo and extract them into `dolby-capture/`.
- **Proprietary files are not in the repo** (Dolby tuning XML, Cirrus amp firmware/tuning `.bin`/`.wmfw`).
  Extract your own from your Windows install with [`tools/extract-windows-files.ps1`](../tools/extract-windows-files.ps1)
  (default destination `%USERPROFILE%\Desktop\linux-migration-backup`, which is also where `summary.py` and `ieq_check.py` look for the XML).

## 2. How to reproduce

Run in PowerShell from the `dolby-capture` folder:

```powershell
.\mute.ps1 on          # mute the speakers
.\mute.ps1 vol 64      # system volume 64%
# in another window: keep the screen from locking
.\caffeine.ps1 -Hours 2

# Phase 1: −20 dBFS sweeps (L+R, L, R); set Dolby to the state to measure, then run
uv run --python 3.12 measure.py --label <state> --reps 2
uv run --python 3.12 analyze.py <state>                  # null test, repeatability
uv run --python 3.12 analyze.py <a> <b>                  # compare two states, write a plot
uv run --python 3.12 summary.py                          # needs the XML (see section 1)

# Phase 2: 209.6 s program, ~4 minutes per state
uv run --python 3.12 gen_program.py                      # if data2\program2.wav is missing
uv run --python 3.12 measure.py --program data2\program2.wav --label <state> --reps 1
uv run --python 3.12 analyze2.py [<state> ...]           # no arguments = all states
uv run --python 3.12 summary2.py

.\mute.ps1 off         # unmute when done
```

The phase 2 program contains: reference sweeps, sweeps at 10 levels (−60…−1 dBFS) each preceded by "settle" noise,
level steps (attack/release), TTS speech (speech / speech + bed / bed only / speech-shaped noise),
stereo noise with correlation +1 / +0.5 / 0 / −1, and bass tones 35–220 Hz.

## 3. Measured states

Both phases measured the same 19 states:

| Group | States |
|---|---|
| Dolby off | `off` (phase 1 only, as reference) |
| Dynamic | `dynamic` |
| Voice | `voice` |
| Music (IEQ) | `music_detailed`, `music_balanced`, `music_warm`, `music_off` |
| Movie (IEQ) | `movie_detailed`, `movie_balanced`, `movie_warm`, `movie_off` |
| Game, Performance mode off (IEQ) | `game_detailed`, `game_balanced`, `game_warm`, `game_off` |
| Game, Performance mode on | `game_perf` |
| Custom 1, flat EQ | `custom_virt{0,1}_lev{0,1}` (virt = Surround virtualizer, lev = Volume leveler) |

Phase 1: 2 repetitions per state, 3 for `off` and `dynamic`. Phase 2: 1 repetition per state.
Extra checks in phase 1: `dynamic_vol20`, `dynamic_vol100` (system volume 20% / 100%), `movie_detailed_muted` (speakers muted).

## 4. Phase 1 results (impulse responses)

`uv run --python 3.12 summary.py`, plot `data/plots/overview.png`.

1. **The volume leveler is the biggest block:** Movie/Game/Custom with the leveler on add +10…+13 dB to a −20 dBFS signal.
   → behaviour depends on level, which is why phase 2 measures many levels.
2. **IEQ matches the tuning XML:** the differences between variants (Detailed−Balanced, Warm−Balanced…) correlate
   r = 0.90–0.95 with the differences between the `ieq_*` curves in the XML. The applied factor is < 1 and differs per profile
   → IEQ is a content-adaptive EQ and needs to be modelled.
3. **Virtualizer** (Dynamic, Movie, Game, Custom virt=1): strong L↔R crossfeed, only below about 5.5 kHz.
   Music and Voice have no crossfeed, consistent with `surround-decoder-enable=0` in the XML.
4. **Voice:** bass cut (−11.6 dB @31 Hz) and a boost of the vocal range (+4…5 dB @0.5–1 kHz), consistent with dialog enhancer amount 8.
5. Repeatability ≤ 0.03 dB for most states. Movie_detailed and game_detailed/off vary by 0.5–1.2 dB due to adaptive processing.

## 5. Phase 2 results (dynamics)

`uv run --python 3.12 summary2.py` → `data2/summary2.json`, `data2/plots/levels.png`.
Per-state details in `data2/analysis_brief.txt` and `data2/<state>/features.json`.

1. **Volume leveler = very strong compression**: Movie/Game/Custom (lev On) add +23…+26 dB at −40 dBFS, +6…+7 dB at −12 dBFS,
   −3 dB at −1 dBFS; the output level is almost flat. At −60 dBFS the gain is lower than at −40 dBFS: there is an expander/gate, so the noise floor is not pulled up.
   Dynamic is a light leveler (+4.5 dB at −40). Music/Voice/Custom lev Off barely compress.
2. **Every profile has a peak limiter**: about −3…−4.6 dB at −1 dBFS (including Music IEQ Off; Voice −5.5 dB). Output is capped at 0 dBFS.
3. **Timing**: attack is usually < 0.1 s (Game Performance 0.76 s; movie_off 1.54 s is an outlier and needs re-checking),
   release about 0.45–0.7 s with the leveler on.
4. **Virtualizer**: uncorrelated noise in (ρ=0) gives ρ ≈ −0.5…−0.7 out, i.e. image widening via out-of-phase crosstalk.
   Music, Voice and Custom virt Off keep ρ = 0, unchanged.
5. **Virtual bass**: not active in any profile (2nd harmonic ≤ −84 dB), consistent with XML `virtual_bass_process_enable=0`.
6. **Dialog enhancer**: Voice/Custom/Dynamic boost speech by +1.3…+3 dB at 2 kHz relative to same-spectrum noise.
   Movie/Game give negative values because the leveler and IEQ overlap with it; to be separated during modelling.

### Summary table

Columns:
- **−60 … −1**: gain at 1 kHz (dB) by input sweep level (dBFS).
- **attack / release** (s) and **Δhigh−low** (dB): from the −40 ↔ −16 dBFS level step; Δ = gain at the high level minus gain at the low level.
- **DE@2k** (dB): speech minus same-spectrum noise at 2 kHz (dialog enhancer).
- **duck** (dB): change in the bed level while speech is present.
- **ρ(0)→**: output stereo correlation for uncorrelated input.
- **H2 max** (dB): largest 2nd harmonic (relative to the fundamental) across the 35–220 Hz bass tones.

| State | −60 | −40 | −24 | −12 | −6 | −1 | attack | release | Δhigh−low | DE@2k | duck | ρ(0)→ | H2 max |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| custom_virt0_lev0 | 2.9 | 3.1 | 1.2 | 0.2 | −1.5 | −3.4 | 0.09 | 0.00 | +0.0 | +3.1 | −0.1 | +0.01 | −99 |
| custom_virt0_lev1 | 16.9 | 22.9 | 16.4 | 5.8 | 1.2 | −3.4 | 0.28 | 0.73 | −1.2 | +1.9 | −1.3 | +0.00 | −90 |
| custom_virt1_lev0 | 6.8 | 5.6 | 2.5 | 0.7 | −1.0 | −3.1 | 0.08 | 0.43 | −4.0 | +3.0 | −1.1 | −0.52 | −102 |
| custom_virt1_lev1 | 20.3 | 25.7 | 16.8 | 5.9 | 1.4 | −3.5 | 0.11 | 0.45 | −5.5 | +1.4 | −2.7 | −0.53 | −90 |
| dynamic | 6.4 | 4.5 | 2.5 | 1.2 | −0.2 | −3.1 | 0.00 | 0.44 | −5.2 | +1.3 | −1.3 | −0.57 | −84 |
| game_balanced | 16.9 | 23.9 | 15.9 | 6.8 | 2.4 | −3.3 | 0.06 | 0.53 | −5.6 | −2.3 | −4.2 | −0.71 | −96 |
| game_detailed | 16.4 | 23.4 | 15.5 | 6.5 | 2.4 | −2.6 | 0.07 | 0.53 | −5.6 | −1.7 | −3.8 | −0.65 | −97 |
| game_off | 17.4 | 23.9 | 15.9 | 6.8 | 2.4 | −2.7 | 0.12 | 0.47 | −5.1 | −1.0 | −2.4 | −0.53 | −91 |
| game_perf | 17.5 | 24.2 | 15.9 | 6.7 | 2.4 | −2.6 | 0.76 | 0.70 | −4.7 | −1.0 | −2.4 | −0.53 | −90 |
| game_warm | 15.8 | 22.3 | 14.7 | 6.0 | 1.4 | −4.6 | 0.07 | 0.53 | −6.0 | −2.4 | −4.4 | −0.72 | −90 |
| movie_balanced | 24.0 | 25.9 | 18.8 | 7.0 | 2.2 | −2.9 | 0.07 | 0.53 | −7.1 | −1.8 | −4.7 | −0.73 | −91 |
| movie_detailed | 23.5 | 25.4 | 18.5 | 6.7 | 1.9 | −3.0 | 0.28 | 0.53 | −7.2 | −1.3 | −4.4 | −0.68 | −98 |
| movie_off | 24.7 | 26.5 | 18.7 | 6.9 | 1.9 | −3.1 | 1.54 | 0.48 | −6.7 | −0.2 | −3.0 | −0.58 | −100 |
| movie_warm | 22.6 | 24.6 | 17.8 | 6.0 | 1.1 | −4.6 | 0.07 | 0.53 | −7.1 | −2.0 | −4.8 | −0.74 | −90 |
| music_balanced | 1.0 | 1.2 | 1.6 | 0.9 | −1.0 | −3.8 | 0.04 | 0.08 | −1.5 | −0.1 | −2.3 | +0.00 | −100 |
| music_detailed | 0.6 | 0.7 | 1.0 | 0.5 | −1.2 | −3.8 | 0.04 | 0.07 | −1.4 | −0.1 | −2.3 | +0.00 | −102 |
| music_off | 1.4 | 1.6 | 1.6 | 0.9 | −1.1 | −4.4 | 0.00 | 0.00 | −0.0 | +0.0 | +0.1 | +0.00 | −97 |
| music_warm | −0.1 | −0.1 | 0.2 | −0.4 | −2.1 | −4.4 | 0.04 | 0.08 | −1.5 | −0.1 | −2.4 | +0.00 | −101 |
| voice | 7.0 | 7.1 | 5.7 | 3.5 | −1.4 | −5.5 | 0.00 | 0.07 | +0.1 | +2.1 | +1.3 | +0.01 | −101 |

## 6. Known limitations

- **Only the (digital) Dolby stage is captured.** The loopback taps the signal before the amps, so the speaker correction/protection
  in the Cirrus amp firmware and the speaker acoustics are not in this data (see [dolby-measurement-plan.md](dolby-measurement-plan.md), section 0 and Phase 3).
- **Speaker endpoint only, 2 channels, 64% system volume.** Other volumes, headphones and multichannel content are not fully measured (section 7).
- **Content-adaptive processing** (IEQ, dialog enhancer, leveler) cannot be reproduced bit-exactly. Some states
  vary by 0.5–1.2 dB between runs (phase 1, item 5).
- **Phase 2 has a single run per state**; attack/release come from one pair of level steps (−40 ↔ −16 dBFS).
- **Dialog enhancer in Movie/Game** is masked by the leveler and IEQ; the table values are not the dialog enhancer's effect in isolation.

## 7. Deferred / help wanted

**Owner's priority for the Linux rebuild:** **Dynamic** (default) and **Game with Performance mode ON** (when gaming).
The items below are not done yet; contributions from anyone with the same (or a similar Dolby DAX3) laptop are welcome:

a) **System-volume dependence above 64%.** Known: 20% and 64% give identical processing; 100% cuts 250–500 Hz
   by about 1.3–1.8 dB on Dynamic (regulator). Unknown: the onset threshold (70/80/90%), whether it is gradual,
   and how other profiles behave. Suggested method: run the phase-1 short program at volumes 70/80/90/100 using
   `.\mute.ps1 vol N`, on `dynamic` and `game_perf` first. Set the volume back to 64% afterwards.

b) **Custom EQ slider mapping (Custom 1–3)**: dB per slider step for each band, band centre frequencies,
   linearity. The owner does not use Custom EQ, so this is low priority. Slider coordinates are in the Appendix.

c) **Headphone endpoint (Dolby Atmos for Headphones)**: needs a 3.5 mm headphone plugged in.

d) **5.1/7.1**: not measurable; the Realtek endpoint is 2-channel (multichannel content is downmixed before Dolby).

e) **Re-check outliers**: attack time of `movie_off` 1.54 s and `game_perf` 0.76 s.

## 8. Practical tips

- The display turns off and Windows locks after a few minutes; once locked, Dolby Access cannot be clicked.
  Run `.\caffeine.ps1 -Hours 2` in the background for the whole session.
- Maximize the Dolby Access window before using the Appendix coordinates (double-click the title bar, around (700,45)).
- The Windows "Click to Do" overlay can pop up on top; bring Dolby Access back to the front before clicking.
- A click occasionally does not register: take a screenshot to confirm the state before starting a measurement.
- When done: restore Dolby to your usual settings, `.\mute.ps1 vol 64` (or your previous volume) and `.\mute.ps1 off`.

---

## Appendix: Dolby Access UI coordinates

For automation (computer use). Frame 1389x868, Dolby Access window maximized.

- Profiles: Dynamic (178,183), Game (165,235), Movie (165,287), Music (165,339), Voice (165,391), Custom 1 (180,443)
- Dolby on/off: More Settings (158,648) → toggle (283,233)
- IEQ (Music/Movie), y = 310: Detailed x=297, Balanced x=393, Warm x=488, Off x=585
- Game: Performance toggle (273,293); IEQ y = 432: x = 296 / 394 / 490 / 586
- Custom 1: Surround virtualizer (282,580), Volume leveler (472,580)
- Custom 1 EQ sliders: x = 321, 394, 468, 541, 614, 688, 762, 835, 908, 981; y: 0 dB = 337, +12 dB = 217, −12 dB = 463
