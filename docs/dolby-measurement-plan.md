English | [Tiếng Việt](dolby-measurement-plan.vi.md)

# Plan for measuring Dolby Atmos (DAX3) in full to recreate it on Linux

Machine: Zephyrus G14 GA403W. Realtek ALC285 codec, subsystem `10431024`. 2x Cirrus CS35L56 amps.
**All of Phases 1–3 must be finished before wiping Windows**, because Dolby only runs on Windows.

> **Status:** Phase 1 confirmed that WASAPI loopback captures the signal after Dolby (no microphone needed). The digital measurements
> are done in two rounds (impulse responses; level and dynamics), each covering 19 states of the speaker endpoint.
> Results, how to reproduce and open items: [dolby-results.md](dolby-results.md).
> Overall plan: [migration-plan.md](migration-plan.md).

---

## 0. What is already available (found on the machine, backed up)

Folder `%USERPROFILE%\Desktop\linux-migration-backup\` (created by [`tools/extract-windows-files.ps1`](../tools/extract-windows-files.ps1)).
These files are proprietary (Dolby / Cirrus Logic / ASUS) and are **not in the repo**; everyone extracts their own from their Windows install.

| File | Contents | Value |
|---|---|---|
| `dolby\DEV_0285_SUBSYS_10431024_PCI_SUBSYS_10241043.xml` | **Dolby tuning file for this exact machine** (DTT 4.3.0.7, tuning 33, dated 2024-03-12) | All parameters of the 10 profiles, in readable text |
| `dolby\Speaker_Default_Atmos3.8.xml`, `Headphone_Default_Generic_Default_Atmos3.8.xml` | Default tuning for speakers and headphones | Used for headphone mode |
| `dolby\Operator_Info_ASUS_ROG.xml`, `Default_settings.xml` | ASUS ROG configuration | Default profile |
| `cirrus-amp\CS35L56_Rev3.11.16.wmfw` + 4 files `10431044_241108_*-init.bin` | Speaker amp firmware and tuning **on Windows** (config `CONF_0531`, shared by GA403W/GA403K) | The "per-speaker tuning" lives here, not in Dolby |

### Key findings
1. **Speaker correction is not in Dolby.** In this machine's file `audio-optimizer-enable=0`, all bands are 0,
   and the `regulator` threshold is 0. Frequency compensation and speaker protection are handled by the **Cirrus amp firmware**.
   On Linux, the kernel loads the Cirrus firmware from `linux-firmware`. If it has the right tuning for `10431024`, the hardware
   will sound like Windows with Dolby OFF. → The Dolby stage is **pure digital signal processing, independent of the speakers**,
   so it can be captured with a digital measurement, no microphone needed.
2. Main profiles in the XML:

| Profile | IEQ | Dialog Enh. | Volume Leveler | Surround/Virtualizer |
|---|---|---|---|---|
| dynamic | on, `ieq_balanced` | on, 5 | off | on, boost 96 |
| movie | off | on, 5 | on, 5 | on, boost 96 |
| music | on | off | off | off |
| game | off | off | on, 0 | on, boost 0 |
| voice | off | on, 8 | off | off |
| voice_onlinecourse | off | on, 5 | on | off |
| personalize_user1–3 | off | on, 10 | on, 3 | on, boost 48 |
| off | all off | | | |

   Also present: 20-band IEQ curves (`ieq_balanced/detailed/warm`, in 1/16 dB units), virtual bass (source 35–160 Hz,
   mixed into 94–469 Hz), `volmax-boost=56`, a 10° virtualizer angle, and a downmix matrix `mix_matrix` (Q14).
3. Dolby attaches the APO as both **MFX and EFX** (`HKLM\SOFTWARE\Dolby\Wrapper`), with the same CLSID.

### Limits to accept
Dolby's algorithms are closed and **content-adaptive**: IEQ adapts to the spectrum, the dialog enhancer detects speech,
the leveler follows perceived loudness. A **bit-exact** recreation is impossible. The realistic goal is **indistinguishable by ear**,
with measurable criteria:
- Static frequency response: within ±0.5 dB (20 Hz–20 kHz, 1/12 oct smoothing).
- Compression curves (input → output per band): within 1 dB. Attack/release: within 20%.
- Stereo image (2×2 / 8×2 matrix): IR correlation ≥ 0.95.
- Blind ABX test on 10 music/movie clips: not distinguishable (p > 0.05).

---

## 1. Phase 1: Validate the capture path (½ day)

**Question:** does WASAPI loopback capture the output **after** Dolby? Microsoft's docs are unclear, and Dolby sits in both MFX and EFX.

Experiment:
1. Play a 1 kHz–20 kHz sweep through the internal speakers (Realtek), record the loopback, twice: Dolby OFF and Dolby `music` (IEQ on).
2. Compare the two recordings:
   - They differ exactly by the IEQ curve → **loopback is post-Dolby**: fully digital, noise-free measurement. *(best case)*
   - They are identical → loopback taps before EFX. Next try: enable Dolby on the **headphone** endpoint (jack plugged in) and record again.
     If that still fails, switch to **plan B (acoustic measurement)**.
3. Check repeatability: measure 5 times; the run-to-run deviation must be < 0.1 dB.

**Plan B (if digital capture is impossible):** use a measurement mic with a calibration file (miniDSP UMIK-1/UMIK-2 or equivalent).
Put the laptop and mic on fixed stands in a quiet room. Do every measurement below twice (Dolby ON / profile OFF), then take the **ratio**
of the two to cancel out the speakers, room and mic. This is less accurate for the dynamic behaviour,
so use the XML parameters to constrain the search space.

---

## 2. Phase 2: Standard test suite (run for EACH profile × EACH volume level)

Test matrix: **10 profiles × 4 Windows volume levels (25/50/75/100%) × 2 endpoints (speakers, headphones)**.
Volume matters because `volmax-boost` and the volume modeler depend on the system volume.
All signals at 48 kHz / float32, with a sync sequence at the start of the file for automatic time alignment.

| # | Signal | What it captures | Matching Dolby block |
|---|---|---|---|
| T1 | 10 s log sweep, −20 dBFS: L only, R only, L+R in phase, L−R out of phase | **True-stereo 2×2 IR** (4 IRs) | Static IEQ, virtualizer, crossfeed, width |
| T2 | Sweeps at −50, −40, −30, −20, −12, −6, −3, 0 dBFS | Level-dependent response | Regulator, DRC, volmax, virtual bass |
| T3 | 1/3-oct band pink noise, rising 2 dB per step | **Static compression curve per band** | Multiband leveler / regulator |
| T4 | Level steps (−40→−10→−40 dB), 100 Hz/1 kHz/5 kHz tone bursts | **Attack / release** | Leveler, DRC |
| T5 | Speech-shaped noise and real speech over music, vs. pink noise with the same long-term spectrum | Speech-specific boost | Dialog enhancer, ducking |
| T6 | Music with different spectra (dark/bright) + pink noise | How IEQ adapts to the spectrum | Intelligent EQ |
| T7 | 5.1 and 7.1 files: a sweep on **each channel** (FL, FR, C, LFE, SL, SR, BL, BR) | **8×2 IR**: how each channel is rendered to stereo | Surround decoder + virtualizer (HRTF) |
| T8 | Stereo with different correlation (0, 0.5, 1) | Upmix and image widening | Surround decoder (2→N upmix) |
| T9 | High-level sines 20–200 Hz | Added 2nd/3rd harmonics | Virtual bass (psychoacoustic) |
| T10 | Silence, background noise | Noise floor, dither | General check |
| T11 | 10 real music/movie clips (30 s) | Reference data for null tests and ABX listening | Overall validation |

Extra for headphones: headphone profile + T7 (this is **Dolby Atmos for Headphones**, the binaural HRTF part).
Extra for Personalize: GEQ at a few slider positions (0, max, min per band) to learn the slider → dB mapping.

**Effort:** about 10 profiles × 4 volumes × ~6 minutes per run ≈ 4 hours of automated running for the speakers, plus ~2 hours for headphones.

### Automating profile switching
There is no public API for switching profiles. In order of preference:
1. Find the registry key or settings file Dolby Access writes when the profile changes (before/after capture with Process Monitor)
   and have the script switch it.
2. Otherwise: an AI agent uses **computer use** to click through Dolby Access, or you click when the script asks.
   The script pauses, asks, then continues.

---

## 3. Phase 3: Hardware measurement on both systems (to separate the speaker stage from the Dolby stage)

Needs a measurement mic, at the same position:
- Windows, **Dolby OFF**: sweeps L, R, L+R at 3 volume levels. This is the "Windows reference hardware".
- After installing Linux, measure exactly the same way: "Linux hardware".
- The difference between the two = woofer routing errors, missing Cirrus amp tuning, or wrong gain. Fix it with a separate **hardware
  compensation EQ** at the end of the chain. The Windows Cirrus firmware is backed up for comparison if `linux-firmware` does not yet have
  a version for `10431024`.

> From here on, everything can only be done on Linux. Windows can be wiped **after** checking that the measurement data is complete and readable.

---

## 4. Phase 4: Rebuild on Linux (PipeWire filter-chain)

Each profile is a **PipeWire virtual sink** (filter-chain). Processing chain:

```
input 2.0/5.1/7.1
 → [Upmix/decoder]        matrix + IRs from T7/T8            (builtin convolver, true-stereo / 8×2)
 → [Virtualizer + static IEQ] 2×2 IR from T1                 (builtin convolver)
 → [Adaptive IEQ]         multiband dynamic EQ               (LSP Dynamic Equalizer, LV2)
 → [Dialog enhancer]      mid/side + dynamic EQ on the vocal range, sidechain (LSP)
 → [Virtual bass]         harmonics 35–160 Hz → 94–469 Hz    (LSP/Calf bass enhancer)
 → [Leveler + Regulator]  multiband compressor + limiter     (LSP Multiband Compressor, Limiter)
 → [Hardware comp. EQ]    from Phase 3                       (builtin biquad)
 → speakers
```

Parameter fitting (done by an AI agent):
1. Express the blocks above as a Python model that runs offline (scipy + offline LV2, e.g. hosted with `lilv`).
2. Run the same T1–T11 signals through the model, compare with the Windows recordings, then **optimise the parameters**
   (`scipy.optimize`/CMA-ES). Initialise with the XML values (IEQ curve, DE amount, virtual bass frequencies…).
3. Wherever the fit is poor, add a block there. Log the error against the criteria in section 0 on every iteration.
4. Generate `~/.config/pipewire/filter-chain.conf.d/dolby-<profile>.conf` + IR `.wav` files.
5. Volume: a WirePlumber (Lua) script changes parameters when the volume changes, reproducing the `volmax`/volume modeler behaviour.
6. Final validation: play T11 through the Linux chain and record it with `pw-record` from the sink monitor. Compare with the Windows recordings
   (null test, spectrum, compression curves), then do ABX listening.

UI: a Noctalia plugin (Luau) "Dolby", where selecting a profile = switching the default sink to `dolby-<profile>`.
Remember the profile per device (speakers / headphones / Bluetooth).

---

## 5. Tasks for an AI agent (Claude Code)

| Step | Where | Agent does | You do |
|---|---|---|---|
| 1 | Windows | Write `measure/` (Python: `numpy`, `scipy`, `soundfile`, `pyaudiowpatch` for WASAPI loopback). Generate signals T1–T11. | Install Python, run the Phase 1 experiment |
| 2 | Windows | Find a way to switch profiles automatically (registry/ProcMon, or computer use) | Approve when the agent asks |
| 3 | Windows | Run the full test matrix, check each file's quality (sync, clipping, SNR) | Leave the machine alone, plugged in, notifications off |
| 4 | Windows | Measure the hardware with Dolby OFF using the mic | Place the mic, keep the room quiet |
| 5 | — | Put the scripts + analysed data in the repo (`dolby-capture/`). Raw `.wav` recordings go to the Releases page; the proprietary XML and firmware stay private and are not uploaded | Check the backup before wiping Windows |
| 6 | Linux | Measure the Linux hardware, build the compensation EQ | Place the mic as before |
| 7 | Linux | Build the model, optimise parameters, generate a filter-chain per profile | ABX listening, feedback |
| 8 | Linux | Noctalia plugin + WirePlumber script | Try it out |

**To buy (optional but recommended):** a measurement mic with a calibration file, a mic stand and a fixed laptop stand.
Only required if Phase 1 shows digital capture is impossible; otherwise the mic is only needed for Phase 3.

---

## Sources
- APO architecture (SFX/MFX/EFX): https://learn.microsoft.com/en-us/windows-hardware/drivers/audio/audio-processing-object-architecture
- WASAPI loopback: https://learn.microsoft.com/en-us/windows/win32/coreaudio/loopback-recording
- CS35L56 firmware on Linux: https://docs.kernel.org/7.2/sound/codecs/cs35l56.html
- G14 2025 quirk (1043:1024): https://lkml.iu.edu/2601.1/06212.html
- ON/OFF measurement approach: https://github.com/shuhaowu/linux-thinkpad-speaker-improvements
