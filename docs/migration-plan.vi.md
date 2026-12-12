[English](migration-plan.md) | Tiếng Việt

# Kế hoạch chuyển từ Windows sang Umbriel + Noctalia

Máy: **ASUS ROG Zephyrus G14 2025 (GA403WM)**: Ryzen AI 9 HX 370 + Radeon 890M, RTX 5060 Laptop,
màn OLED Samsung `SDC419C`, loa Realtek ALC285 + 2 amp Cirrus **CS35L56**, webcam + **IR camera** `13d3:52ba`.
Hiện có trên Windows: Dolby Access, Dolby Vision Access, DolbyAPO, ASUS GameVisual (ICC hiệu chuẩn theo panel).

---

## 1. Umbriel và Noctalia là gì

| | Umbriel | Noctalia (v5.7.0) |
|---|---|---|
| Loại | Wayland **compositor** (trình quản lý cửa sổ) | **Desktop shell** (bar, launcher, control center, lock screen, thông báo…) |
| Điểm chính | Bố cục scrolling/dwindle/master/stacking, workspace, tab, scratchpad, blur/animation, shader GLSL, **HDR, VRR, tearing**, Xwayland tích hợp, IPC `umbriel msg` | Runtime native (Wayland + OpenGL ES, **không còn Qt/Quickshell** từ v5), cấu hình TOML hot-reload, **plugin viết bằng Luau**, theming cho terminal/GTK/Qt |
| Quan hệ | Chạy độc lập hoặc kèm Noctalia; Noctalia được thiết kế để tích hợp với Umbriel | Cũng chạy trên Niri, Hyprland, Sway, Labwc, KDE… |
| Độ chín | Tài liệu tự nhận "young and actively evolving", cấu hình có thể đổi giữa các bản | v5 cài riêng, không migrate cài đặt v4 |

Cài đặt Umbriel: Arch `sudo pacman -S umbriel` (repo extra), Fedora (Terra) `sudo dnf install umbriel`,
Debian/Ubuntu qua repo `pkg.noctalia.dev`, NixOS qua flake `github:noctalia-dev/umbriel`.

**Distro khuyên dùng: Arch hoặc CachyOS (dựa trên Arch).** Lý do: Umbriel có sẵn trong repo chính thức,
và asus-linux nói Arch là distro duy nhất maintainer của `asusctl` hỗ trợ trực tiếp.

---

## 2. Thứ KHÔNG chuyển được: game Riot

Vanguard (Valorant, LoL) **không chạy trên Linux** và Riot không có kế hoạch hỗ trợ.
→ **Quyết định: bỏ Windows hoàn toàn, chấp nhận không chơi game Riot.** Cài Linux chiếm toàn bộ ổ.
Trước khi xoá: làm xong mọi phép đo trong [dolby-measurement-plan.vi.md](dolby-measurement-plan.vi.md) (chỉ làm được trên Windows), và tạo **USB
recovery của ASUS** hoặc lưu image Windows phòng khi phải bảo hành.

---

## 3. Thay thế Dolby Atmos (mô phỏng loa)

**Sự thật:** DolbyAPO là DLL Windows có bản quyền, nên không port binary được. Thứ "port" được là **đáp ứng âm thanh**
của nó: đo lại rồi tái tạo bằng DSP trên PipeWire.

### Bước 0: kernel (bắt buộc, nếu thiếu thì loa nghe như lon)
- Bản vá ALSA *"hda/realtek: Add quirk for Asus Zephyrus G14 2025 using CS35L56, fix speakers"* (01/2026, đã được
  Takashi Iwai nhận) có remap woofer sang DAC1 cho GA403W. Cần kernel mới (CachyOS/Arch đều đủ). Mic tai nghe vẫn còn lỗi.
- Nếu loa nhỏ: kiểm tra control "AMP speaker" trong `alsamixer`.

### Bước 1: đo Dolby trên Windows NGAY BÂY GIỜ (trước khi xoá)
Cách làm theo dự án [linux-thinkpad-speaker-improvements]: phát sine sweep, thu bằng mic ngoài (USB mic, hoặc điện thoại để cố định
chỗ ngồi), thu **2 lần: Dolby ON và Dolby OFF**, ở cùng vị trí và âm lượng.
Bộ lọc = `đáp ứng(ON) / đáp ứng(OFF)`. Sai số của mic sẽ triệt tiêu nhau vì cả hai lần đều qua cùng mic.
Đo cho từng mode bạn hay dùng (Dynamic / Movie / Music / Game).

> **Cập nhật:** thực tế không cần micro. WASAPI loopback lấy được tín hiệu **sau** Dolby, nên tầng Dolby đã được đo
> hoàn toàn bằng số (19 trạng thái, 2 giai đoạn). Xem [dolby-results.vi.md](dolby-results.vi.md).

### Bước 2: tái tạo trên Linux
- **EasyEffects** (Convolver + EQ + Multiband compressor + Limiter + Bass enhancer) hoặc **JamesDSP (JDSP4Linux)**.
  JamesDSP có convolver, crossfeed, surround, AutoEQ và preset theo từng thiết bị.
- IR chỉ bắt được phần tuyến tính (EQ/pha). Phần động của Dolby (volume leveler, dialogue enhancer) thì
  thêm compressor/limiter thủ công.
- Tham khảo thêm: [EasyEffects-Presets] (có chain "Dolby Atmos-inspired"), [easyeffects-irs-profiles-database].
- Bản nhẹ, không cần GUI: viết thẳng **PipeWire filter-chain** (convolver + biquad) thành sink ảo.

### Việc giao cho AI agent
1. Viết script Python: tạo sweep, khử tích chập (deconvolution), tính bộ lọc ON/OFF, làm mượt 1/6 octave, xuất `.irs` 48 kHz.
2. Sinh preset EasyEffects JSON / file `filter-chain.conf` cho từng mode.
3. Vòng kiểm chứng: đo lại trên Linux bằng cùng mic, so đường cong với Windows và chỉnh đến khi lệch dưới ±2 dB.

---

## 4. Thay thế Dolby Vision / profile màu

**Sự thật:** "Dolby Vision" trên laptop = chế độ HDR + tinh chỉnh theo panel. Thứ quý nhất đang nằm trên ổ là
**ICC hiệu chuẩn nhà máy của chính panel này**:
`C:\ProgramData\ASUS\GameVisual\GA403WM_1002_834C419C*.icm` (iGPU AMD) và `GA403WM_10DE_*` (NVIDIA),
kèm `ASUS_DCIP3`, `ASUS_DisplayP3`, `ASUS_sRGB`. **Sao lưu lại** (script [`tools/backup-before-migration.ps1`](../tools/backup-before-migration.ps1) làm việc này).

Trên Umbriel:
- HDR theo từng output: `hdr = "auto" | "on" | "fullscreen" | "off"`. "auto" dựa vào metadata app gửi lên;
  nội dung Xwayland không gắn tag thì không tự nhận được.
- ICC hỗ trợ qua **lcms2**, nạp ICC GameVisual ở trên.
- Lưu ý chung của Linux: chưa có cách dùng ICC khi đang bật HDR (KDE cũng chưa làm được). Chuyển SDR↔HDR màn sẽ đen một chút.
- Màn OLED nên để desktop chạy trên **iGPU AMD** (ổn định nhất cho HDR/VRR), dGPU NVIDIA chỉ dùng khi chơi game hoặc tính toán.

Phát video:
- **mpv 0.42** (`vo=gpu-next`, libplacebo): có Wayland color management trực tiếp, tone-map HDR, xử lý metadata
  Dolby Vision (Profile 5/8, Profile 7 được cải thiện). Dùng `[profile]` + `auto-profiles` để tự chọn preset theo nội dung.
- Chromium đã có HDR video trên Wayland (NVIDIA có thể còn lỗi).

### Việc giao cho AI agent
- Viết `mpv.conf` gồm các profile "Cinema/Vivid/Natural" theo đúng vai trò của Dolby Vision modes.
- Viết **plugin Noctalia (Luau)** làm "Dolby panel": một nút chuyển cùng lúc preset âm thanh (EasyEffects)
  + profile màu/HDR (Umbriel IPC). Cách này thay được giao diện Dolby Access.

---

## 5. Mở khoá khuôn mặt (thay Windows Hello)

Máy **có IR camera thật** (`ASUS IR camera`, `13d3:52ba`, interface MI_02), đúng điều kiện để dùng **Howdy**.

1. `linux-enable-ir-emitter` (AUR, bản 7.0 beta): `sudo linux-enable-ir-emitter configure`, chạy ở phòng sáng,
   ngồi gần camera, không dùng camera trong lúc chạy. Có người dùng ASUS bị đèn IR chỉ nháy 1 lần rồi ra ảnh đen,
   nên đây là bước rủi ro nhất và cần thử từ USB live trước.
2. **Howdy 3.0 beta** (`howdy-git`/`howdy` AUR, module `pam_howdy.so`). Đặt `device_path` vào node `/dev/video*` của IR.
3. PAM: thêm `auth sufficient pam_howdy.so` lên đầu file PAM của:
   - Noctalia lock screen (v5.7 có tuỳ chọn xác thực PAM, mặc định bật cho vân tay). **Tên file service trong `/etc/pam.d/`
     chưa xác nhận được**, phải xem sau khi cài.
   - Noctalia Greeter (greetd) để đăng nhập.
   - `sudo` / polkit (tuỳ chọn).
4. Không xuất được template Windows Hello, phải enroll lại bằng `howdy add`.

**Cảnh báo bảo mật:** Howdy chống giả mạo kém hơn Windows Hello rất nhiều. Đừng dùng nó cho `sudo`, chỉ dùng cho lock screen.
Hãy giữ password làm bước dự phòng và mã hoá đĩa bằng LUKS + password (Howdy không mở được LUKS lúc boot).

### Việc giao cho AI agent
- Viết script kiểm tra: liệt kê `/dev/video*`, chọn đúng node IR, chụp thử frame, báo đèn IR có sáng hay không.
- Sinh và kiểm tra file PAM, có rollback, tránh tự khoá mình ra ngoài (luôn mở sẵn một TTY root khi sửa PAM).

---

## 6. Phần ASUS riêng

- `asusctl` (profile quạt/hiệu năng, giới hạn sạc, Aura), `rog-control-center`. Lightbar G14 2025 **chưa** được asusd hỗ trợ.
- Chuyển GPU / MUX: có nguồn nói asusctl đã bỏ `supergfxctl`. **Kiểm tra changelog asusctl trước khi cài.**
- NVIDIA RTX 50: dùng driver `nvidia-open`. Dòng RTX 50 trên một số máy ASUS 2025 đang bị khoá công suất (50 W) trên Linux.
- Tài liệu Umbriel **không nhắc tới NVIDIA/multi-GPU**, nên phải thử thực tế. Nếu lỗi thì chạy compositor trên iGPU AMD.

---

## 7. Lộ trình

**Giai đoạn A: trên Windows (làm trước)**
1. ~~Chạy [`tools/backup-before-migration.ps1`](../tools/backup-before-migration.ps1)~~ (đã xong). File tuning Dolby DAX3 và
   firmware amp Cirrus thì trích bằng [`tools/extract-windows-files.ps1`](../tools/extract-windows-files.ps1)
   (file có bản quyền, chỉ để dùng riêng, không đưa vào repo).
2. ~~Đo toàn bộ profile Dolby theo [dolby-measurement-plan.vi.md](dolby-measurement-plan.vi.md)~~ (phần đo số đã xong,
   kết quả ở [dolby-results.vi.md](dolby-results.vi.md)).
3. Lưu BitLocker recovery key và tạo USB recovery / image Windows.

**Giai đoạn B: thử bằng USB live CachyOS**
4. Kiểm tra loa (2 woofer có kêu không), IR emitter, HDR trên OLED, NVIDIA.

**Giai đoạn C: cài đặt**
5. Cài Arch/CachyOS (toàn bộ ổ, LUKS) + Umbriel + Noctalia + Noctalia Greeter.
6. `asusctl`, driver NVIDIA, EasyEffects/JamesDSP + IR, ICC + HDR, Howdy.

**Giai đoạn D: AI agent**
7. Đưa toàn bộ cấu hình vào một repo dotfiles (`~/.config/umbriel`, `noctalia`, `easyeffects`, `mpv`, `pam.d` snippets).
   Dùng Claude Code làm từng việc ở mục 3, 4, 5 và có vòng đo hoặc kiểm chứng cho mỗi việc.

## Nguồn
- Umbriel: https://docs.noctalia.dev/umbriel/installation/ · https://docs.noctalia.dev/umbriel/display-features/
- Noctalia: https://github.com/noctalia-dev/noctalia · https://docs.noctalia.dev/noctalia/v5.7.0/lockscreen/
- Loa G14 2025: https://patchew.org/linux/20260112-asus-rog-audio-v1-1-513957b4704e@vinarskis.com
- [linux-thinkpad-speaker-improvements]: https://github.com/shuhaowu/linux-thinkpad-speaker-improvements
- [EasyEffects-Presets]: https://github.com/JackHack96/EasyEffects-Presets · JamesDSP: https://github.com/Audio4Linux/JDSP4Linux
- [easyeffects-irs-profiles-database]: https://awesome.ecosyste.ms/projects/github.com%2Fhazelshantz%2Feasyeffects-irs-profiles-database
- HDR/mpv: https://wiki.archlinux.org/title/HDR · https://phoronix.com/news/MPV-0.42-Released · https://bugs.kde.org/show_bug.cgi?id=514239
- Howdy: https://wiki.archlinux.org/title/Howdy · https://github.com/EmixamPP/linux-enable-ir-emitter
- ASUS: https://asus-linux.org/guides/arch-guide/ · https://github.com/wxllow/zephyrus-g14-2025-linux
- Riot: https://notebookcheck.net/riot-games-vanguard-no-longer-starts-on-boot-for-supported-pcs.1330138.0.html

