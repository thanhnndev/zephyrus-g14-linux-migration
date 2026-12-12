English | [Tiếng Việt](migration-plan.vi.md)

# Plan for moving from Windows to Umbriel + Noctalia

Machine: **ASUS ROG Zephyrus G14 2025 (GA403WM)**: Ryzen AI 9 HX 370 + Radeon 890M, RTX 5060 Laptop,
Samsung OLED panel `SDC419C`, Realtek ALC285 speakers + 2x Cirrus **CS35L56** amps, webcam + **IR camera** `13d3:52ba`.
Currently on Windows: Dolby Access, Dolby Vision Access, DolbyAPO, ASUS GameVisual (per-panel calibrated ICC).

---

## 1. What Umbriel and Noctalia are

| | Umbriel | Noctalia (v5.7.0) |
|---|---|---|
| Type | Wayland **compositor** (window manager) | **Desktop shell** (bar, launcher, control center, lock screen, notifications…) |
| Highlights | Scrolling/dwindle/master/stacking layouts, workspaces, tabs, scratchpad, blur/animations, GLSL shaders, **HDR, VRR, tearing**, built-in Xwayland, `umbriel msg` IPC | Native runtime (Wayland + OpenGL ES, **no more Qt/Quickshell** since v5), hot-reloaded TOML config, **plugins written in Luau**, theming for terminal/GTK/Qt |
| Relationship | Runs standalone or with Noctalia; Noctalia is designed to integrate with Umbriel | Also runs on Niri, Hyprland, Sway, Labwc, KDE… |
| Maturity | The docs call it "young and actively evolving"; config may change between releases | v5 installs separately and does not migrate v4 settings |

Installing Umbriel: Arch `sudo pacman -S umbriel` (extra repo), Fedora (Terra) `sudo dnf install umbriel`,
Debian/Ubuntu via the `pkg.noctalia.dev` repo, NixOS via the `github:noctalia-dev/umbriel` flake.

**Recommended distro: Arch or CachyOS (Arch-based).** Reasons: Umbriel is in the official repos,
and asus-linux states Arch is the only distro the `asusctl` maintainers support directly.

---

## 2. What CANNOT move over: Riot games

Vanguard (Valorant, LoL) **does not run on Linux** and Riot has no plans to support it.
→ **Decision: drop Windows entirely and accept not playing Riot games.** Linux takes the whole drive.
Before wiping: finish every measurement in [dolby-measurement-plan.md](dolby-measurement-plan.md) (only possible on Windows), and create an **ASUS
recovery USB** or save a Windows image in case of a warranty claim.

---

## 3. Replacing Dolby Atmos (speaker emulation)

**Fact:** DolbyAPO is a proprietary Windows DLL, so the binary cannot be ported. What can be "ported" is its **audio response**:
measure it and recreate it with DSP on PipeWire.

### Step 0: kernel (required, otherwise the speakers sound like a tin can)
- The ALSA patch *"hda/realtek: Add quirk for Asus Zephyrus G14 2025 using CS35L56, fix speakers"* (01/2026, accepted by
  Takashi Iwai) remaps the woofers to DAC1 for the GA403W. Needs a recent kernel (CachyOS/Arch are both fine). The headset mic is still broken.
- If the speakers are quiet: check the "AMP speaker" control in `alsamixer`.

### Step 1: measure Dolby on Windows NOW (before wiping)
Approach from the [linux-thinkpad-speaker-improvements] project: play a sine sweep, record with an external mic (USB mic, or a phone to fix
the listening position), record **twice: Dolby ON and Dolby OFF**, at the same position and volume.
Filter = `response(ON) / response(OFF)`. Mic errors cancel out because both recordings go through the same mic.
Measure each mode you use (Dynamic / Movie / Music / Game).

> **Update:** in practice no microphone was needed. WASAPI loopback captures the signal **after** Dolby, so the Dolby stage was measured
> entirely digitally (19 states, 2 phases). See [dolby-results.md](dolby-results.md).

### Step 2: recreate on Linux
- **EasyEffects** (Convolver + EQ + Multiband compressor + Limiter + Bass enhancer) or **JamesDSP (JDSP4Linux)**.
  JamesDSP has a convolver, crossfeed, surround, AutoEQ and per-device presets.
- An IR only captures the linear part (EQ/phase). For Dolby's dynamic parts (volume leveler, dialogue enhancer),
  add a compressor/limiter by hand.
- Further reference: [EasyEffects-Presets] (includes a "Dolby Atmos-inspired" chain), [easyeffects-irs-profiles-database].
- Lightweight, GUI-free option: write a **PipeWire filter-chain** (convolver + biquads) directly as a virtual sink.

### Tasks for an AI agent
1. Write a Python script: generate sweeps, deconvolve, compute the ON/OFF filter, apply 1/6-octave smoothing, export a 48 kHz `.irs`.
2. Generate EasyEffects JSON presets / a `filter-chain.conf` per mode.
3. Verification loop: re-measure on Linux with the same mic, compare the curves with Windows and tune until within ±2 dB.

---

## 4. Replacing Dolby Vision / colour profiles

**Fact:** "Dolby Vision" on a laptop = HDR mode + per-panel tuning. The most valuable thing on the drive is
**the factory calibration ICC of this specific panel**:
`C:\ProgramData\ASUS\GameVisual\GA403WM_1002_834C419C*.icm` (AMD iGPU) and `GA403WM_10DE_*` (NVIDIA),
plus `ASUS_DCIP3`, `ASUS_DisplayP3`, `ASUS_sRGB`. **Back them up** (the script [`tools/backup-before-migration.ps1`](../tools/backup-before-migration.ps1) does this).

On Umbriel:
- Per-output HDR: `hdr = "auto" | "on" | "fullscreen" | "off"`. "auto" relies on metadata sent by the app;
  untagged Xwayland content is not detected automatically.
- ICC support via **lcms2**; load the GameVisual ICC above.
- General Linux caveat: there is no way yet to use an ICC profile while HDR is on (KDE can't either). Switching SDR↔HDR blanks the screen briefly.
- With the OLED panel, run the desktop on the **AMD iGPU** (most stable for HDR/VRR); use the NVIDIA dGPU only for gaming or compute.

Video playback:
- **mpv 0.42** (`vo=gpu-next`, libplacebo): direct Wayland color management, HDR tone mapping, Dolby Vision metadata
  handling (Profile 5/8, improved Profile 7). Use `[profile]` + `auto-profiles` to pick presets automatically by content.
- Chromium has HDR video on Wayland (NVIDIA may still have bugs).

### Tasks for an AI agent
- Write an `mpv.conf` with "Cinema/Vivid/Natural" profiles that mirror the role of the Dolby Vision modes.
- Write a **Noctalia plugin (Luau)** as a "Dolby panel": one switch that changes the audio preset (EasyEffects)
  and the colour/HDR profile (Umbriel IPC) together. This replaces the Dolby Access UI.

---

## 5. Face unlock (replacing Windows Hello)

The machine **has a real IR camera** (`ASUS IR camera`, `13d3:52ba`, interface MI_02), which is what **Howdy** needs.

1. `linux-enable-ir-emitter` (AUR, 7.0 beta): `sudo linux-enable-ir-emitter configure`, run it in a bright room,
   sit close to the camera, and don't use the camera while it runs. Some ASUS users report the IR LED flashing only once and then black frames,
   so this is the riskiest step and should be tried from a live USB first.
2. **Howdy 3.0 beta** (`howdy-git`/`howdy` AUR, module `pam_howdy.so`). Set `device_path` to the IR `/dev/video*` node.
3. PAM: add `auth sufficient pam_howdy.so` at the top of the PAM file for:
   - the Noctalia lock screen (v5.7 has a PAM authentication option, on by default for fingerprint). **The service file name in `/etc/pam.d/`
     is not confirmed yet**; check after installing.
   - Noctalia Greeter (greetd) for login.
   - `sudo` / polkit (optional).
4. Windows Hello templates cannot be exported; re-enroll with `howdy add`.

**Security warning:** Howdy's anti-spoofing is far weaker than Windows Hello. Don't use it for `sudo`, only for the lock screen.
Keep a password as fallback and encrypt the disk with LUKS + password (Howdy cannot unlock LUKS at boot).

### Tasks for an AI agent
- Write a check script: list `/dev/video*`, pick the right IR node, grab a test frame, report whether the IR LED lights up.
- Generate and validate the PAM files with rollback, avoiding locking yourself out (always keep a root TTY open while editing PAM).

---

## 6. ASUS-specific bits

- `asusctl` (fan/performance profiles, charge limit, Aura), `rog-control-center`. The G14 2025 lightbar is **not yet** supported by asusd.
- GPU switching / MUX: some sources say asusctl has dropped `supergfxctl`. **Check the asusctl changelog before installing.**
- NVIDIA RTX 50: use the `nvidia-open` driver. RTX 50 on some 2025 ASUS laptops is power-limited (50 W) on Linux.
- The Umbriel docs **don't mention NVIDIA/multi-GPU**, so this must be tested in practice. If it breaks, run the compositor on the AMD iGPU.

---

## 7. Roadmap

**Stage A: on Windows (do first)**
1. ~~Run [`tools/backup-before-migration.ps1`](../tools/backup-before-migration.ps1)~~ (done). The Dolby DAX3 tuning file and
   Cirrus amp firmware are extracted with [`tools/extract-windows-files.ps1`](../tools/extract-windows-files.ps1)
   (proprietary files, for personal use only, not included in the repo).
2. ~~Measure every Dolby profile per [dolby-measurement-plan.md](dolby-measurement-plan.md)~~ (digital measurements done,
   results in [dolby-results.md](dolby-results.md)).
3. Save the BitLocker recovery key and create a recovery USB / Windows image.

**Stage B: test from a CachyOS live USB**
4. Check the speakers (do both woofers play?), IR emitter, HDR on the OLED, NVIDIA.

**Stage C: install**
5. Install Arch/CachyOS (whole drive, LUKS) + Umbriel + Noctalia + Noctalia Greeter.
6. `asusctl`, NVIDIA driver, EasyEffects/JamesDSP + IRs, ICC + HDR, Howdy.

**Stage D: AI agent**
7. Put all configuration in a dotfiles repo (`~/.config/umbriel`, `noctalia`, `easyeffects`, `mpv`, `pam.d` snippets).
   Use Claude Code for each task in sections 3, 4 and 5, with a measurement or verification loop for each.

## Sources
- Umbriel: https://docs.noctalia.dev/umbriel/installation/ · https://docs.noctalia.dev/umbriel/display-features/
- Noctalia: https://github.com/noctalia-dev/noctalia · https://docs.noctalia.dev/noctalia/v5.7.0/lockscreen/
- G14 2025 speakers: https://patchew.org/linux/20260112-asus-rog-audio-v1-1-513957b4704e@vinarskis.com
- [linux-thinkpad-speaker-improvements]: https://github.com/shuhaowu/linux-thinkpad-speaker-improvements
- [EasyEffects-Presets]: https://github.com/JackHack96/EasyEffects-Presets · JamesDSP: https://github.com/Audio4Linux/JDSP4Linux
- [easyeffects-irs-profiles-database]: https://awesome.ecosyste.ms/projects/github.com%2Fhazelshantz%2Feasyeffects-irs-profiles-database
- HDR/mpv: https://wiki.archlinux.org/title/HDR · https://phoronix.com/news/MPV-0.42-Released · https://bugs.kde.org/show_bug.cgi?id=514239
- Howdy: https://wiki.archlinux.org/title/Howdy · https://github.com/EmixamPP/linux-enable-ir-emitter
- ASUS: https://asus-linux.org/guides/arch-guide/ · https://github.com/wxllow/zephyrus-g14-2025-linux
- Riot: https://notebookcheck.net/riot-games-vanguard-no-longer-starts-on-boot-for-supported-pcs.1330138.0.html
