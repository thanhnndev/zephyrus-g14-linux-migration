[English](dolby-results.md) | Tiếng Việt

# Kết quả đo Dolby Atmos (DAX3) trên loa G14 GA403WM

Tài liệu này tổng hợp kết quả đo phần xử lý loa Dolby Atmos (DAX3) của Windows trên ASUS ROG Zephyrus G14
(GA403WM, Realtek ALC285 + 2 amp Cirrus CS35L56), dùng để dựng lại trên Linux bằng PipeWire filter-chain.
Kế hoạch đo đầy đủ: [dolby-measurement-plan.vi.md](dolby-measurement-plan.vi.md).
Bối cảnh chuyển hệ điều hành: [migration-plan.vi.md](migration-plan.vi.md).

- **Giai đoạn 1** (đáp ứng xung, 19 trạng thái): xong 2026-12-11.
- **Giai đoạn 2** (chuỗi mức to, attack/release của leveler, dialog enhancer, tương quan stereo, virtual bass,
  19 trạng thái): xong 2026-12-12.

---

## 1. Thiết lập đo

- **Đường thu: WASAPI loopback của "Speakers (Realtek)"**, 48 kHz float32. Không dùng micro.
  - Dolby OFF: bản thu trùng tín hiệu phát (null −66.8 dB, gain 0.00 dB) → loopback sạch.
  - Dolby ON: thấy đủ EQ, virtualizer, leveler → loopback lấy tín hiệu **sau** Dolby.
  - Tắt tiếng loa (mute) không đổi kết quả (lệch 0.01 dB) → mọi phép đo chạy với **loa tắt tiếng**, máy im lặng.
- **Volume hệ thống: 64%** cho mọi phép đo (xem mục 7 về sự phụ thuộc vào volume).
- **Python** chạy qua `uv run --python 3.12` (các script khai báo thư viện ngay trong file, `uv` tự cài).
- Đổi profile Dolby bằng tay hoặc bằng AI agent điều khiển Dolby Access (computer use), xem [Phụ lục](#phụ-lục-toạ-độ-giao-diện-dolby-access).
- Script nằm trong [`dolby-capture/`](../dolby-capture/):

| Script | Việc |
|---|---|
| [`measure.py`](../dolby-capture/measure.py) | Phát tín hiệu ra loa mặc định, đồng thời thu loopback |
| [`analyze.py`](../dolby-capture/analyze.py) | Giai đoạn 1: null-test, độ lặp lại, so sánh 2 trạng thái |
| [`summary.py`](../dolby-capture/summary.py) | Giai đoạn 1: bảng tổng, so IEQ với file tuning XML, `data/plots/overview.png` |
| [`ieq_check.py`](../dolby-capture/ieq_check.py) | Giai đoạn 1: kiểm tra riêng IEQ so với XML |
| [`gen_program.py`](../dolby-capture/gen_program.py) | Giai đoạn 2: sinh chương trình tín hiệu `data2/program2.wav` + `.json` |
| [`analyze2.py`](../dolby-capture/analyze2.py) | Giai đoạn 2: trích đặc trưng → `data2/<trạng thái>/features.json` |
| [`summary2.py`](../dolby-capture/summary2.py) | Giai đoạn 2: bảng tổng → `data2/summary2.json`, `data2/plots/levels.png` |
| [`mute.ps1`](../dolby-capture/mute.ps1) | `on` / `off` / `status` / `vol N`: tắt tiếng loa, đặt volume hệ thống |
| [`caffeine.ps1`](../dolby-capture/caffeine.ps1) | Giữ màn hình và máy luôn bật trong lúc đo |

### Dữ liệu
- `dolby-capture/data/`: giai đoạn 1 (`<trạng thái>/meta.json`, `summary.json`, `plots/`).
- `dolby-capture/data2/`: giai đoạn 2 (`<trạng thái>/features.json`, `analysis_brief.txt`, `summary2.json`, `plots/`).
- **Bản thu `.wav` gốc không nằm trong git**: tải ở trang Releases của repo rồi giải nén vào `dolby-capture/`.
- **File có bản quyền không nằm trong repo** (file tuning Dolby XML, firmware/tuning amp Cirrus `.bin`/`.wmfw`).
  Tự trích từ máy Windows của bạn bằng [`tools/extract-windows-files.ps1`](../tools/extract-windows-files.ps1)
  (mặc định lưu vào `%USERPROFILE%\Desktop\linux-migration-backup`, cũng là chỗ `summary.py` và `ieq_check.py` tìm file XML).

## 2. Cách lặp lại phép đo

Chạy trong PowerShell, tại thư mục `dolby-capture`:

```powershell
.\mute.ps1 on          # tắt tiếng loa
.\mute.ps1 vol 64      # volume hệ thống 64%
# cửa sổ khác: giữ máy không khoá màn hình
.\caffeine.ps1 -Hours 2

# Giai đoạn 1: sweep −20 dBFS (L+R, L, R), đặt Dolby về trạng thái cần đo rồi chạy
uv run --python 3.12 measure.py --label <trạng thái> --reps 2
uv run --python 3.12 analyze.py <trạng thái>            # null-test, độ lặp lại
uv run --python 3.12 analyze.py <a> <b>                 # so sánh 2 trạng thái, xuất biểu đồ
uv run --python 3.12 summary.py                          # cần file XML (xem mục 1)

# Giai đoạn 2: chương trình 209.6 s, ~4 phút/trạng thái
uv run --python 3.12 gen_program.py                      # nếu chưa có data2\program2.wav
uv run --python 3.12 measure.py --program data2\program2.wav --label <trạng thái> --reps 1
uv run --python 3.12 analyze2.py [<trạng thái> ...]      # không tham số = tất cả
uv run --python 3.12 summary2.py

.\mute.ps1 off         # bật tiếng lại khi xong
```

Chương trình giai đoạn 2 gồm: sweep tham chiếu, sweep ở 10 mức (−60…−1 dBFS) có nhiễu "settle" trước mỗi sweep,
bước nhảy mức (attack/release), giọng nói TTS (giọng / giọng + nền / nền / nhiễu cùng phổ),
nhiễu stereo có tương quan +1 / +0.5 / 0 / −1, và tone trầm 35–220 Hz.

## 3. Các trạng thái đã đo

Cả hai giai đoạn đo cùng 19 trạng thái:

| Nhóm | Trạng thái |
|---|---|
| Tắt Dolby | `off` (chỉ giai đoạn 1, làm mốc) |
| Dynamic | `dynamic` |
| Voice | `voice` |
| Music (IEQ) | `music_detailed`, `music_balanced`, `music_warm`, `music_off` |
| Movie (IEQ) | `movie_detailed`, `movie_balanced`, `movie_warm`, `movie_off` |
| Game, Performance mode tắt (IEQ) | `game_detailed`, `game_balanced`, `game_warm`, `game_off` |
| Game, Performance mode bật | `game_perf` |
| Custom 1, EQ phẳng | `custom_virt{0,1}_lev{0,1}` (virt = Surround virtualizer, lev = Volume leveler) |

Giai đoạn 1: mỗi trạng thái 2 lần, riêng `off` và `dynamic` 3 lần. Giai đoạn 2: mỗi trạng thái 1 lần.
Kiểm tra thêm ở giai đoạn 1: `dynamic_vol20`, `dynamic_vol100` (volume hệ thống 20% / 100%), `movie_detailed_muted` (loa tắt tiếng).

## 4. Kết quả giai đoạn 1 (đáp ứng xung)

`uv run --python 3.12 summary.py`, biểu đồ `data/plots/overview.png`.

1. **Volume leveler là khối lớn nhất:** Movie/Game/Custom khi bật leveler cộng +10…+13 dB cho tín hiệu −20 dBFS.
   → hành vi phụ thuộc mức to, vì vậy giai đoạn 2 đo nhiều mức.
2. **IEQ khớp với file tuning XML:** chênh lệch giữa các biến thể (Detailed−Balanced, Warm−Balanced…) tương quan
   r = 0.90–0.95 với chênh lệch các đường `ieq_*` trong XML. Hệ số áp dụng < 1 và khác nhau theo profile
   → IEQ là EQ thích nghi theo nội dung, cần mô hình hoá.
3. **Virtualizer** (Dynamic, Movie, Game, Custom virt=1): crossfeed L↔R mạnh, chỉ dưới khoảng 5.5 kHz.
   Music và Voice không có crossfeed, khớp với `surround-decoder-enable=0` trong XML.
4. **Voice:** cắt trầm (−11.6 dB @31 Hz) và tăng dải giọng (+4…5 dB @0.5–1 kHz), đúng dialog enhancer amount 8.
5. Độ lặp lại ≤ 0.03 dB ở hầu hết trạng thái. Movie_detailed và game_detailed/off dao động 0.5–1.2 dB do xử lý thích nghi.

## 5. Kết quả giai đoạn 2 (động học)

`uv run --python 3.12 summary2.py` → `data2/summary2.json`, `data2/plots/levels.png`.
Chi tiết từng trạng thái ở `data2/analysis_brief.txt` và `data2/<trạng thái>/features.json`.

1. **Volume leveler = nén rất mạnh**: Movie/Game/Custom (lev On) cộng +23…+26 dB ở −40 dBFS, +6…+7 dB ở −12 dBFS,
   −3 dB ở −1 dBFS; mức ra gần như phẳng. Ở −60 dBFS gain thấp hơn ở −40 dBFS: có expander/gate, không kéo nhiễu nền lên.
   Dynamic là leveler nhẹ (+4.5 dB ở −40). Music/Voice/Custom lev Off gần như không nén.
2. **Mọi profile đều có limiter đỉnh**: khoảng −3…−4.6 dB ở −1 dBFS (kể cả Music IEQ Off; Voice −5.5 dB). Đầu ra bị chặn ở 0 dBFS.
3. **Thời gian**: attack thường < 0.1 s (Game Performance 0.76 s; movie_off 1.54 s là ngoại lệ, cần xem lại),
   release khoảng 0.45–0.7 s khi leveler bật.
4. **Virtualizer**: nhiễu không tương quan vào (ρ=0) thì ra ρ ≈ −0.5…−0.7, tức là mở rộng ảnh bằng crosstalk ngược pha.
   Music, Voice, Custom virt Off thì ρ = 0, không đổi.
5. **Virtual bass**: không có ở profile nào (hài bậc 2 ≤ −84 dB), khớp XML `virtual_bass_process_enable=0`.
6. **Dialog enhancer**: Voice/Custom/Dynamic tăng +1.3…+3 dB ở 2 kHz cho giọng so với nhiễu cùng phổ.
   Movie/Game cho kết quả âm do leveler và IEQ chồng lên, sẽ tách ra lúc mô hình hoá.

### Bảng tổng hợp

Cột:
- **−60 … −1**: gain tại 1 kHz (dB) theo mức sweep vào (dBFS).
- **attack / release** (s) và **Δcao−thấp** (dB): từ bước nhảy mức −40 ↔ −16 dBFS; Δ = gain ở mức cao trừ gain ở mức thấp.
- **DE@2k** (dB): giọng trừ nhiễu cùng phổ, tại 2 kHz (dialog enhancer).
- **duck** (dB): mức nền thay đổi khi có giọng nói.
- **ρ(0)→**: hệ số tương quan stereo ở đầu ra khi đầu vào không tương quan.
- **H2 max** (dB): hài bậc 2 lớn nhất (so với cơ bản) trên các tone trầm 35–220 Hz.

| Trạng thái | −60 | −40 | −24 | −12 | −6 | −1 | attack | release | Δcao−thấp | DE@2k | duck | ρ(0)→ | H2 max |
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

## 6. Giới hạn đã biết

- **Chỉ bắt được tầng Dolby (số).** Loopback lấy tín hiệu trước amp, nên phần bù loa/bảo vệ loa trong firmware amp Cirrus
  và âm học của loa không có trong dữ liệu này (xem [dolby-measurement-plan.vi.md](dolby-measurement-plan.vi.md), mục 0 và Giai đoạn 3).
- **Chỉ đo endpoint loa, 2 kênh, volume hệ thống 64%.** Volume khác, tai nghe và nội dung đa kênh chưa được đo đủ (mục 7).
- **Xử lý thích nghi theo nội dung** (IEQ, dialog enhancer, leveler): không tái tạo bit-exact được. Một số trạng thái
  dao động 0.5–1.2 dB giữa các lần đo (giai đoạn 1, mục 5).
- **Giai đoạn 2 mỗi trạng thái chỉ đo 1 lần**; attack/release lấy từ một cặp bước nhảy mức (−40 ↔ −16 dBFS).
- **Dialog enhancer ở Movie/Game** bị leveler và IEQ che lấp, số trong bảng chưa phải hiệu ứng riêng của dialog enhancer.

## 7. Để sau / cần đóng góp

**Ưu tiên của chủ máy khi dựng lại trên Linux:** **Dynamic** (mặc định) và **Game với Performance mode bật** (khi chơi game).
Các phần dưới đây chưa làm, ai có cùng máy (hoặc máy tương tự có Dolby DAX3) có thể đóng góp:

a) **Phụ thuộc vào volume hệ thống trên 64%.** Đã biết: 20% và 64% cho xử lý giống hệt nhau; 100% giảm vùng 250–500 Hz
   khoảng 1.3–1.8 dB ở Dynamic (regulator). Chưa biết: bắt đầu từ ngưỡng nào (70/80/90%), có thay đổi dần dần không,
   và các profile khác ra sao. Cách đề xuất: chạy chương trình ngắn của giai đoạn 1 ở volume 70/80/90/100 bằng
   `.\mute.ps1 vol N`, làm `dynamic` và `game_perf` trước. Nhớ trả volume về 64% sau khi đo.

b) **Ánh xạ thanh trượt Custom EQ (Custom 1–3)**: mỗi nấc thanh trượt bằng bao nhiêu dB cho từng band, tần số trung tâm
   các band, có tuyến tính không. Chủ máy không dùng Custom EQ nên ưu tiên thấp. Toạ độ thanh trượt ở Phụ lục.

c) **Endpoint tai nghe (Dolby Atmos for Headphones)**: cần cắm tai nghe 3.5 mm.

d) **5.1/7.1**: không đo được, endpoint Realtek chỉ có 2 kênh (nội dung đa kênh bị downmix trước Dolby).

e) **Kiểm tra lại các giá trị ngoại lệ**: attack của `movie_off` 1.54 s và `game_perf` 0.76 s.

## 8. Mẹo thực tế khi đo

- Màn hình tự tắt rồi Windows khoá máy sau vài phút; khi đã khoá thì không bấm được Dolby Access.
  Chạy `.\caffeine.ps1 -Hours 2` ở nền trong suốt buổi đo.
- Phóng to cửa sổ Dolby Access trước khi dùng toạ độ ở Phụ lục (double-click thanh tiêu đề, khoảng (700,45)).
- Cửa sổ Windows "Click to Do" có thể hiện đè lên; đưa Dolby Access lên trước lại rồi mới bấm.
- Có lúc một cú bấm không ăn: chụp màn hình kiểm tra đúng trạng thái trước khi bắt đầu đo.
- Đo xong: trả Dolby về cấu hình bạn hay dùng, `.\mute.ps1 vol 64` (hoặc volume cũ) và `.\mute.ps1 off`.

---

## Phụ lục: toạ độ giao diện Dolby Access

Dùng cho tự động hoá (computer use). Khung ảnh 1389x868, cửa sổ Dolby Access phóng to.

- Profile: Dynamic (178,183), Game (165,235), Movie (165,287), Music (165,339), Voice (165,391), Custom 1 (180,443)
- Bật/tắt Dolby: More Settings (158,648) → toggle (283,233)
- IEQ (Music/Movie), y = 310: Detailed x=297, Balanced x=393, Warm x=488, Off x=585
- Game: Performance toggle (273,293); IEQ y = 432: x = 296 / 394 / 490 / 586
- Custom 1: Surround virtualizer (282,580), Volume leveler (472,580)
- Thanh trượt EQ Custom 1: x = 321, 394, 468, 541, 614, 688, 762, 835, 908, 981; y: 0 dB = 337, +12 dB = 217, −12 dB = 463
