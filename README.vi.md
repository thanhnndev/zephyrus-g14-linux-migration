[English](README.md) | Tiếng Việt

# Nghiên cứu chuyển Zephyrus G14 (GA403WM) sang Linux

Nghiên cứu, script và dữ liệu đo để chuyển **ASUS ROG Zephyrus G14 2025 (GA403WM)** từ Windows sang Linux,
dùng compositor Wayland **Umbriel** và desktop shell **Noctalia**, mà không mất những tính năng OEM từng giữ máy ở lại Windows:

- **Xử lý loa Dolby Atmos**: đo như hộp đen trên Windows, sau đó dựng lại bằng `filter-chain` của PipeWire.
- **Profile màu màn hình** (ICC hiệu chuẩn nhà máy / GameVisual): dùng ICC trên Linux.
- **Mở khoá bằng khuôn mặt** (camera IR): dùng Howdy.

Phần chính của repo là **bộ đo loopback đầy đủ cho Dolby Atmos (DAX3) trên loa laptop**:
19 trạng thái profile và biến thể, đo không dùng micro (WASAPI loopback, loa tắt tiếng), nên dữ liệu không lẫn tiếng ồn phòng.

## Phần cứng

| Bộ phận | Chi tiết |
|---|---|
| Laptop | ASUS ROG Zephyrus G14 2025, GA403WM |
| CPU / iGPU | AMD Ryzen AI 9 HX 370 / Radeon 890M |
| dGPU | NVIDIA RTX 5060 Laptop |
| Màn hình | Samsung OLED (SDC419C) |
| Codec âm thanh | Realtek ALC285 (`HDAUDIO DEV_0285 SUBSYS_10431024`) |
| Amp loa | 2× Cirrus Logic CS35L56 |
| Camera IR | USB `13d3:52ba` |

## Cấu trúc repo

```
docs/
  migration-plan.vi.md            Kế hoạch tổng: Windows → Umbriel + Noctalia (Dolby, ICC, Howdy, phần mềm)
  dolby-measurement-plan.vi.md    Cách đo Dolby Atmos và cách dựng lại trên Linux
  dolby-results.vi.md             Kết quả đo, cách đo lại, các phần để sau
dolby-capture/
  measure.py                   Phát tín hiệu thử và thu đầu ra Dolby qua WASAPI loopback
  gen_program.py               Tạo chương trình đo giai đoạn 2 (sweep, bước nhảy mức, giọng nói, stereo, tone)
  analyze.py / summary.py      Phân tích giai đoạn 1 (đáp ứng xung, IEQ, virtualizer)
  analyze2.py / summary2.py    Phân tích giai đoạn 2 (đường nén leveler, attack/release, dialog enhancer, stereo, bass)
  ieq_check.py                 So IEQ đo được với mục tiêu trong file tuning XML của Dolby
  mute.ps1 / caffeine.ps1      Tắt tiếng/chỉnh volume và giữ máy không ngủ khi đo lâu
  data/                        Giai đoạn 1: meta.json từng trạng thái, biểu đồ, summary.json
  data2/                       Giai đoạn 2: features.json từng trạng thái, biểu đồ, summary2.json, mô tả chương trình đo
tools/
  backup-before-migration.ps1  Sao lưu ICC và thông tin phần cứng trước khi xoá Windows
  extract-windows-files.ps1    Chép file tuning Dolby XML và tuning amp Cirrus CỦA MÁY BẠN (repo không phân phối lại)
```

## Bản ghi thô

Các bản ghi `.wav` (khoảng 1.6 GB, float 32-bit, 48 kHz) không nằm trong git.
Tải ở [trang Releases](../../releases) rồi giải nén **tại thư mục gốc của repo**. File nén chứa sẵn đường dẫn
`dolby-capture/data/...` và `dolby-capture/data2/...`, nên các file sẽ nằm đúng cạnh `meta.json` tương ứng.

## Kết quả chính (đến hiện tại)

| Khối | Dolby làm gì trên máy này |
|---|---|
| Volume leveler | Nén kéo lên rất mạnh ở Movie/Game/Custom: +23…+26 dB ở −40 dBFS, +6…+7 dB ở −12 dBFS. Dynamic nhẹ (+4.5 dB ở −40 dBFS). Music/Voice gần như không nén. Tín hiệu rất nhỏ (−60 dBFS) được kéo ít hơn (expander, không kéo nhiễu nền lên). |
| Limiter đỉnh | Có ở mọi profile: −3…−4.6 dB khi vào −1 dBFS, đầu ra chặn ở 0 dBFS. |
| Thời gian leveler | Attack thường < 0.1 s, release khoảng 0.45–0.7 s. |
| Intelligent EQ | Detailed/Balanced/Warm khớp mục tiêu trong file tuning XML của Dolby (r = 0.90–0.95). |
| Virtualizer | Mở rộng âm trường bằng crossfeed ngược pha dưới khoảng 5.5 kHz; đầu vào không tương quan ra ρ ≈ −0.5…−0.7. Tắt ở Music/Voice. |
| Dialog enhancer | +1.3…+3 dB ở 2 kHz cho giọng nói (Voice/Dynamic/Custom). |
| Virtual bass | Không profile nào dùng. |
| Tuning loa | Không nằm trong Dolby mà nằm trong firmware/tuning của amp Cirrus CS35L56. |

Chi tiết và bảng đầy đủ: [docs/dolby-results.vi.md](docs/dolby-results.vi.md).
Ưu tiên khi dựng lại trên Linux: **Dynamic** (mặc định) và **Game bật Performance mode** (khi chơi game).

## Đo lại

Cần: Windows có Dolby Access, [uv](https://docs.astral.sh/uv/), đầu ra mặc định là loa laptop.
Thư viện Python được khai báo ngay trong từng script (PEP 723), nên `uv` tự cài.

```powershell
cd dolby-capture
.\mute.ps1 on                      # tắt tiếng loa: loopback vẫn thu đủ đầu ra của Dolby
uv run --python 3.12 gen_program.py
# chọn profile trong Dolby Access, rồi:
uv run --python 3.12 measure.py --program data2\program2.wav --label dynamic --reps 1
uv run --python 3.12 analyze2.py dynamic
uv run --python 3.12 summary2.py
```

Khi đang thu, tắt mọi âm thanh khác (thông báo, trình duyệt, nhạc), vì loopback thu mọi thứ đang phát.

## Để sau / cần đóng góp

Đây là những phần còn thiếu. Rất hoan nghênh đóng góp, nhất là số đo từ các model ASUS khác. Xem
[các issue gắn nhãn `help wanted`](../../issues?q=is%3Aissue+label%3A%22help+wanted%22).

Chủ repo đã chuyển máy sang Linux, nên các mục ghi **cần Windows** chỉ làm được bởi người có G14 còn chạy Windows và Dolby Access
([các issue `needs-windows`](../../issues?q=is%3Aissue+label%3Aneeds-windows)).

- **Volume hệ thống trên 64 %** (cần Windows, ưu tiên thấp, [#1](../../issues/1)): 20 % và 64 % giống hệt nhau, 100 % giảm 250–500 Hz khoảng 1.3–1.8 dB (Dynamic). Bắt đầu từ mức nào, và có áp dụng cho các profile khác không?
- **Ánh xạ thanh EQ Custom** (cần Windows, [#2](../../issues/2)): Custom 1–3, mỗi nấc bao nhiêu dB, tần số trung tâm từng band, có tuyến tính không.
- **Đầu ra tai nghe** (cần Windows, [#3](../../issues/3)): Dolby Atmos for Headphones.
- **Đo lại các điểm bất thường** (cần Windows, [#4](../../issues/4)): attack của `movie_off` (1.54 s) và `game_perf` (0.76 s).
- **5.1/7.1**: không đo được, endpoint loa chỉ có 2 kênh.
- **Dựng lại trên Linux**: preset PipeWire filter-chain, chuyển profile bằng WirePlumber, plugin Noctalia.

## Đóng góp

- Mở issue ghi rõ model máy, mã `SUBSYS` của codec, phiên bản Dolby Access và các trạng thái đã đo.
- Không upload file độc quyền (tuning XML của Dolby, firmware Cirrus). Số đo rút ra từ chúng thì được.
- Phải đo bằng loopback, không dùng micro, để các số đo so sánh được với nhau.

## Giấy phép

Code: [MIT](LICENSE). Tài liệu và dữ liệu đo: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Không liên kết với Dolby Laboratories, ASUS hay Cirrus Logic. Dolby, Dolby Atmos và Dolby Vision là thương hiệu của Dolby Laboratories.
