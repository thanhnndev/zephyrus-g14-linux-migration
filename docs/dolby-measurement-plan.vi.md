[English](dolby-measurement-plan.md) | Tiếng Việt

# Kế hoạch đo toàn bộ Dolby Atmos (DAX3) để tái hiện trên Linux

Máy: Zephyrus G14 GA403W. Codec Realtek ALC285, subsystem `10431024`. 2 amp Cirrus CS35L56.
**Phải làm xong toàn bộ Giai đoạn 1–3 trước khi xoá Windows**, vì Dolby chỉ chạy được trên Windows.

> **Trạng thái:** Giai đoạn 1 đã xác nhận WASAPI loopback lấy tín hiệu sau Dolby (không cần micro). Phần đo số đã làm xong
> theo hai đợt (đáp ứng xung; mức to và động học), mỗi đợt 19 trạng thái của endpoint loa.
> Kết quả, cách lặp lại và các phần còn để ngỏ: [dolby-results.vi.md](dolby-results.vi.md).
> Kế hoạch tổng thể: [migration-plan.vi.md](migration-plan.vi.md).

---

## 0. Những gì đã có sẵn (tìm thấy trên máy, đã sao lưu)

Thư mục `%USERPROFILE%\Desktop\linux-migration-backup\` (tạo bằng [`tools/extract-windows-files.ps1`](../tools/extract-windows-files.ps1)).
Các file này có bản quyền (Dolby / Cirrus Logic / ASUS) nên **không có trong repo**; mỗi người tự trích từ máy Windows của mình.

| File | Nội dung | Giá trị |
|---|---|---|
| `dolby\DEV_0285_SUBSYS_10431024_PCI_SUBSYS_10241043.xml` | **File tuning Dolby của đúng máy này** (DTT 4.3.0.7, tuning 33, ngày 12/03/2024) | Toàn bộ tham số của 10 profile, ở dạng chữ đọc được |
| `dolby\Speaker_Default_Atmos3.8.xml`, `Headphone_Default_Generic_Default_Atmos3.8.xml` | Tuning mặc định cho loa và tai nghe | Dùng cho chế độ tai nghe |
| `dolby\Operator_Info_ASUS_ROG.xml`, `Default_settings.xml` | Cấu hình của ASUS ROG | Profile mặc định |
| `cirrus-amp\CS35L56_Rev3.11.16.wmfw` + 4 file `10431044_241108_*-init.bin` | Firmware và tuning của amp loa **trên Windows** (cấu hình `CONF_0531`, dùng chung cho GA403W/GA403K) | Phần "tinh chỉnh theo loa" nằm ở đây, không nằm trong Dolby |

### Phát hiện quan trọng
1. **Phần sửa loa không nằm trong Dolby.** Trong file của máy này `audio-optimizer-enable=0`, các band đều bằng 0,
   và `regulator` có threshold bằng 0. Việc bù tần số và bảo vệ loa do **firmware amp Cirrus** đảm nhận.
   Trên Linux, kernel nạp firmware Cirrus từ `linux-firmware`. Nếu có đúng tuning cho `10431024` thì phần cứng
   sẽ kêu giống Windows lúc Dolby OFF. → Tầng Dolby chỉ là **xử lý tín hiệu thuần số, không phụ thuộc loa**,
   nên có thể bắt nó bằng phép đo số (digital), không cần micro.
2. Các profile chính trong XML:

| Profile | IEQ | Dialog Enh. | Volume Leveler | Surround/Virtualizer |
|---|---|---|---|---|
| dynamic | bật, `ieq_balanced` | bật, 5 | tắt | bật, boost 96 |
| movie | tắt | bật, 5 | bật, 5 | bật, boost 96 |
| music | bật | tắt | tắt | tắt |
| game | tắt | tắt | bật, 0 | bật, boost 0 |
| voice | tắt | bật, 8 | tắt | tắt |
| voice_onlinecourse | tắt | bật, 5 | bật | tắt |
| personalize_user1–3 | tắt | bật, 10 | bật, 3 | bật, boost 48 |
| off | tắt hết | | | |

   Ngoài ra còn: đường IEQ 20 band (`ieq_balanced/detailed/warm`, đơn vị 1/16 dB), virtual bass (nguồn 35–160 Hz,
   trộn 94–469 Hz), `volmax-boost=56`, góc virtualizer 10°, và ma trận downmix `mix_matrix` (Q14).
3. Dolby gắn APO ở cả **MFX và EFX** (`HKLM\SOFTWARE\Dolby\Wrapper`), cùng một CLSID.

### Giới hạn phải chấp nhận
Thuật toán của Dolby là đóng và **thích nghi theo nội dung**: IEQ chỉnh theo phổ, dialog enhancer nhận diện giọng nói,
leveler theo độ to cảm nhận. Không thể tái tạo **bit-exact**. Mục tiêu thực tế là **không phân biệt được khi nghe**,
với tiêu chí đo được:
- Đáp ứng tần số tĩnh: lệch ≤ ±0.5 dB (20 Hz–20 kHz, làm mượt 1/12 oct).
- Đường nén (đầu vào → đầu ra theo band): lệch ≤ 1 dB. Attack/release: lệch ≤ 20%.
- Ảnh âm thanh stereo (ma trận 2×2 / 8×2): tương quan IR ≥ 0.95.
- Nghe mù ABX trên 10 đoạn nhạc/phim: không phân biệt được (p > 0.05).

---

## 1. Giai đoạn 1: Kiểm chứng đường thu (½ ngày)

**Câu hỏi:** WASAPI loopback có bắt được đầu ra **sau** Dolby không? Tài liệu Microsoft không nói rõ, Dolby lại nằm ở cả MFX lẫn EFX.

Thí nghiệm:
1. Phát sweep 1 kHz–20 kHz qua loa trong (Realtek), thu loopback, làm 2 lần: Dolby OFF và Dolby `music` (IEQ bật).
2. So sánh hai bản thu:
   - Khác nhau đúng như đường IEQ → **loopback là sau Dolby**: đo số toàn phần, không nhiễu. *(trường hợp tốt nhất)*
   - Giống nhau → loopback lấy trước EFX. Thử tiếp: bật Dolby trên endpoint **tai nghe** (gắn jack) rồi thu lại.
     Nếu vẫn không được thì chuyển sang **phương án B (đo âm học)**.
3. Kiểm tra độ lặp lại: đo 5 lần, độ lệch giữa các lần phải < 0.1 dB.

**Phương án B (nếu không thu số được):** dùng micro đo có file hiệu chuẩn (miniDSP UMIK-1/UMIK-2 hoặc tương đương).
Đặt laptop và micro trên giá cố định, phòng yên tĩnh. Mọi phép đo bên dưới làm 2 lần (Dolby ON / profile OFF), rồi lấy **tỉ số**
giữa hai lần để triệt tiêu ảnh hưởng của loa, phòng và micro. Phương án này kém chính xác hơn ở phần động học,
vì vậy dùng các tham số trong XML để giới hạn không gian tìm kiếm.

---

## 2. Giai đoạn 2: Bộ đo chuẩn (chạy cho MỖI profile × MỖI mức volume)

Ma trận đo: **10 profile × 4 mức volume Windows (25/50/75/100%) × 2 endpoint (loa, tai nghe)**.
Volume quan trọng vì `volmax-boost` và volume modeler phụ thuộc mức âm lượng hệ thống.
Mọi tín hiệu ở 48 kHz / float32, có chuỗi đồng bộ đầu file để tự căn thời gian.

| # | Tín hiệu | Thu được gì | Khối Dolby tương ứng |
|---|---|---|---|
| T1 | Log sweep 10 s, −20 dBFS: chỉ L, chỉ R, L+R cùng pha, L−R ngược pha | **IR true-stereo 2×2** (4 IR) | IEQ tĩnh, virtualizer, crossfeed, độ rộng |
| T2 | Sweep ở −50, −40, −30, −20, −12, −6, −3, 0 dBFS | Đáp ứng thay đổi theo mức to | Regulator, DRC, volmax, virtual bass |
| T3 | Nhiễu hồng theo band 1/3 oct, tăng dần mức 2 dB/bước | **Đường nén tĩnh theo từng band** | Multiband leveler / regulator |
| T4 | Bước nhảy mức (−40→−10→−40 dB), tone burst 100 Hz/1 kHz/5 kHz | **Attack / release** | Leveler, DRC |
| T5 | Nhiễu dạng giọng nói (speech-shaped) và giọng thật đè lên nhạc, so với nhiễu hồng cùng phổ dài hạn | Phần tăng riêng cho giọng nói | Dialog enhancer, ducking |
| T6 | Nhạc có phổ khác nhau (tối/sáng) + nhiễu hồng | IEQ thích nghi theo phổ thế nào | Intelligent EQ |
| T7 | File 5.1 và 7.1: sweep **từng kênh** (FL, FR, C, LFE, SL, SR, BL, BR) | **IR 8×2**: mỗi kênh được dựng vào stereo ra sao | Surround decoder + virtualizer (HRTF) |
| T8 | Stereo có tương quan khác nhau (0, 0.5, 1) | Upmix và mở rộng ảnh âm | Surround decoder (upmix 2→N) |
| T9 | Sine 20–200 Hz mức cao | Hài bậc 2/3 sinh thêm | Virtual bass (psychoacoustic) |
| T10 | Im lặng, nhiễu nền | Sàn nhiễu, dither | Kiểm tra chung |
| T11 | 10 đoạn nhạc/phim thật (30 s) | Dữ liệu tham chiếu để null-test và nghe ABX | Kiểm chứng tổng thể |

Thêm cho tai nghe: profile tai nghe + T7 (đây chính là **Dolby Atmos for Headphones**, phần binaural HRTF).
Thêm cho Personalize: GEQ ở vài vị trí thanh trượt (0, max, min từng band) để học ánh xạ thanh trượt → dB.

**Khối lượng:** khoảng 10 profile × 4 volume × ~6 phút mỗi lượt ≈ 4 giờ chạy tự động cho loa, thêm ~2 giờ cho tai nghe.

### Tự động hoá việc đổi profile
Không có API công khai để đổi profile. Thứ tự ưu tiên:
1. Tìm khoá registry hoặc file settings mà Dolby Access ghi lại khi đổi profile (chụp trước/sau bằng Process Monitor)
   rồi script tự đổi.
2. Nếu không được: AI agent dùng **computer-use** bấm Dolby Access, hoặc bạn tự bấm khi script yêu cầu.
   Script dừng lại, hỏi, rồi chạy tiếp.

---

## 3. Giai đoạn 3: Đo phần cứng ở cả hai hệ (để tách tầng loa khỏi tầng Dolby)

Cần micro đo, làm ở cùng vị trí:
- Windows, **Dolby OFF**: sweep L, R, L+R ở 3 mức volume. Đây là "phần cứng chuẩn Windows".
- Sau khi cài Linux, đo lại y hệt: "phần cứng Linux".
- Chênh lệch giữa hai lần = lỗi định tuyến woofer, tuning amp Cirrus thiếu, hoặc gain sai. Sửa bằng một **EQ bù phần cứng**
  riêng, đặt cuối chuỗi xử lý. Firmware Cirrus của Windows đã sao lưu để đối chiếu nếu `linux-firmware` chưa có
  bản cho `10431024`.

> Từ đây chỉ còn làm được trên Linux. Có thể xoá Windows **sau khi** đã kiểm tra dữ liệu đo đủ và đọc được.

---

## 4. Giai đoạn 4: Dựng lại trên Linux (PipeWire filter-chain)

Mỗi profile là một **sink ảo PipeWire** (filter-chain). Chuỗi xử lý:

```
input 2.0/5.1/7.1
 → [Upmix/decoder]        ma trận + IR từ T7/T8         (builtin convolver, true-stereo / 8×2)
 → [Virtualizer + IEQ tĩnh] IR 2×2 từ T1                 (builtin convolver)
 → [IEQ thích nghi]       dynamic EQ nhiều band          (LSP Dynamic Equalizer, LV2)
 → [Dialog enhancer]      mid/side + dynamic EQ dải giọng, sidechain (LSP)
 → [Virtual bass]         sinh hài 35–160 Hz → 94–469 Hz  (LSP/Calf bass enhancer)
 → [Leveler + Regulator]  multiband compressor + limiter  (LSP Multiband Compressor, Limiter)
 → [EQ bù phần cứng]      từ Giai đoạn 3                 (biquad builtin)
 → loa
```

Cách khớp tham số (AI agent làm):
1. Xuất các khối trên thành mô hình Python có thể chạy offline (scipy + bản offline của LV2, ví dụ host bằng `lilv`).
2. Cho chính các tín hiệu T1–T11 chạy qua mô hình, so với bản thu từ Windows, rồi **tối ưu tham số**
   (`scipy.optimize`/CMA-ES). Khởi tạo bằng giá trị trong XML (IEQ curve, DE amount, tần số virtual bass…).
3. Thiếu khớp ở đâu thì thêm khối ở đó. Mỗi vòng ghi lại sai số theo các tiêu chí ở mục 0.
4. Sinh file `~/.config/pipewire/filter-chain.conf.d/dolby-<profile>.conf` + IR `.wav`.
5. Theo volume: script WirePlumber (Lua) đổi tham số khi volume thay đổi, tái tạo hành vi của `volmax`/volume modeler.
6. Kiểm chứng cuối: phát T11 qua chuỗi Linux và thu lại bằng `pw-record` từ monitor của sink. So sánh với bản thu Windows
   (null-test, phổ, đường nén), rồi nghe ABX.

Giao diện: plugin Noctalia (Luau) "Dolby", chọn profile = đổi default sink sang `dolby-<profile>`.
Nhớ profile theo thiết bị (loa / tai nghe / Bluetooth).

---

## 5. Việc giao cho AI agent (Claude Code)

| Bước | Ở đâu | Agent làm | Bạn làm |
|---|---|---|---|
| 1 | Windows | Viết `measure/` (Python: `numpy`, `scipy`, `soundfile`, `pyaudiowpatch` cho WASAPI loopback). Sinh tín hiệu T1–T11. | Cài Python, chạy thí nghiệm Giai đoạn 1 |
| 2 | Windows | Tìm cách đổi profile tự động (registry/ProcMon, hoặc computer-use) | Duyệt khi agent hỏi |
| 3 | Windows | Chạy toàn bộ ma trận đo, kiểm tra chất lượng từng file (đồng bộ, clipping, SNR) | Để máy yên, cắm sạc, tắt thông báo |
| 4 | Windows | Đo phần cứng Dolby OFF bằng micro | Đặt micro, giữ phòng yên tĩnh |
| 5 | — | Đưa script + dữ liệu phân tích vào repo (`dolby-capture/`). Bản thu `.wav` gốc để ở trang Releases; XML và firmware có bản quyền giữ riêng, không đưa lên | Kiểm tra bản sao lưu rồi mới xoá Windows |
| 6 | Linux | Đo phần cứng Linux, dựng EQ bù | Đặt micro như cũ |
| 7 | Linux | Dựng mô hình, tối ưu tham số, sinh filter-chain cho từng profile | Nghe ABX, góp ý |
| 8 | Linux | Plugin Noctalia + script WirePlumber | Dùng thử |

**Cần mua (tuỳ chọn, nhưng nên có):** micro đo có file hiệu chuẩn, chân micro và giá cố định laptop.
Chỉ bắt buộc nếu Giai đoạn 1 cho thấy không thu số được; nếu không thì micro chỉ dùng cho Giai đoạn 3.

---

## Nguồn
- Tài liệu kiến trúc APO (SFX/MFX/EFX): https://learn.microsoft.com/en-us/windows-hardware/drivers/audio/audio-processing-object-architecture
- WASAPI loopback: https://learn.microsoft.com/en-us/windows/win32/coreaudio/loopback-recording
- Firmware CS35L56 trên Linux: https://docs.kernel.org/7.2/sound/codecs/cs35l56.html
- Quirk G14 2025 (1043:1024): https://lkml.iu.edu/2601.1/06212.html
- Cách đo ON/OFF: https://github.com/shuhaowu/linux-thinkpad-speaker-improvements
