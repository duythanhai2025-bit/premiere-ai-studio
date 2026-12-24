# Pro Sound Design 5 Lớp & Zero-Truncation ADR (Premiere Pro v2.0)

Tài liệu chuẩn hóa quy trình dựng âm thanh, SFX, BGM và lồng tiếng ADR cho video quay người thật (Live-Action Comedy/Action/Drama) trên **Adobe Premiere Pro 2023+**, đúc kết trực tiếp từ quá trình nâng cấp Tập 10 từ **3/10 → 7/10** và thiết kế để cập nhật Kaizen liên tục lên **9–10/10**.

---

## 1. Kiến Trúc 8 Track Âm Thanh Chuẩn Premiere Pro (`A1`–`A8`, 0% Trùng Đè Clip)

Tuyệt đối không dồn mọi SFX vào 2 track rồi để Premiere Pro tự ghi đè cắt cụt clip trước đó. Luôn chuẩn hóa đúng **8 Audio Tracks**:

| Track | Tên Bin Premiere | Vai trò | Mức âm lượng chuẩn | Xử lý EQ / Không gian |
| :--- | :--- | :--- | :--- | :--- |
| **`A1`** | `01_AI_Voice_A1_Pro` | **Voice / ADR nhân vật** (vua của bản mix) | `0 dB` *(Peak `-1.5 dBFS`)* | High-Pass `80 Hz`, boost rõ chữ `+2.5 dB @ 3.5 kHz`, Compressor `2.5:1` |
| **`A2`** | `02_Pro_Foley_A2` | **Foley vật lý Lớp 1** (bước chân, rơi đồ, đấm, cửa, bụng đói, tim đập) | `-12` đến `-4.5 dB` | Cảnh trong nhà thêm Reverb/Room reflection rất nhẹ (`6–10% wet`) |
| **`A3`** | `03_Pro_Accent_A3` | **Comedy / Drama Accent** (tiết chế, giảm ≥45% so với kiểu nhồi đều) | `-13` đến `-7.5 dB` | High-Pass `110 Hz` để không tranh bass với cú đấm ở `A2/A8` |
| **`A4`** | `04_Pro_BGM_A4` | **Adaptive Mood BGM + Hard Music Cut + Auto-Ducking** | `-15.5` đến `-17.5 dB` *(Duck xuống `-22.5` đến `-23 dB` dưới thoại)* | **Vocal-Pocket EQ:** khoét `-3.5 dB @ 2.2 kHz` để nhạc không bao giờ đè thoại |
| **`A5`** | `05_Pro_Emote_A5` | **Character Emotes phi ngôn ngữ** (hét, thở gấp, cười, đau) | `-6` đến `-4.5 dB` | **Bắt buộc chạy De-clash:** chỉ giữ ở khoảng không có thoại `A1` |
| **`A6`** | `06_Pro_Trans_A6` | **Transitions & Shock Hits** (`Tape Rewind`, `Record Scratch`, `Whoosh`, `Police Siren`) | `-11` đến `-5.5 dB` | Khóa đúng điểm cắt cảnh hoặc điểm Hard Music Cut |
| **`A7`** | `07_Pro_Ambience_A7` | **Continuous Ambience / Room Tone Bed** | `-22 dB` *(Indoor)* / `-33 dB` *(Outdoor)* | Bake thành **1 file WAV liền mạch duy nhất** crossfade theo bối cảnh Trong nhà ↔ Ngoài sân, Low-Pass `3.8 kHz` |
| **`A8`** | `08_Pro_Layer2_A8` | **Layered Foley / Impact Lớp 2** (chống overwrite trên Premiere) | `-9` đến `-6 dB` | Chứa âm đánh chồng đồng thời (`low_thud`, `fruit_roll`, `dun_dun_dun`, `chain_jingle`) |

---

## 2. Luật Khóa Khung Hình & Đỉnh Sóng (`Frame-Locked Visual & Transient Sync`)

1. **CẤM rải SFX theo tỷ lệ `%` mù (`0.05`, `0.35`, `0.70` của shot):** Mọi SFX đặt theo `%` đều lệch `0.3s–1.5s` so với hành động thật, gây cảm giác giả ngay lập tức.
2. **Bắt buộc kiểm khung hình thật bằng mắt (`2–4 fps` Contact Sheets):**
   - Sau khi khóa đường cắt `V1`, trích xuất bảng contact sheet gắn timestamp (`mm:ss.ff`) cho toàn bộ tập và dùng `read_file` kiểm tra trực tiếp từng khung hình để ghi nhận **mốc giây va chạm / đổi biểu cảm thật** (`visual_hit_sec`).
3. **Bắt buộc bù độ trễ đỉnh sóng (`Transient Offset Compensation`):**
   - Đo thời điểm bắt đầu đỉnh sóng (`onset/peak`) của mỗi file SFX trước khi đặt (ví dụ: `low_thud` trễ `0.28s`, `gold_jingle` trễ `0.40s`, `plastic_box_grab` trễ `0.24s`, `mgs_alert` trễ `0.10s`).
   - Đặt `startSec = max(0, visual_hit_sec - transient_offset)` để đỉnh âm thanh đập trúng **đúng frame chạm (sai số `0.00s`)**.
4. **Quy tắc Ghép 3 Lớp cho Va Chạm Lớn (Daniel Schiffer Rule):**
   - Một cú đánh/đập hộp/đá không bao giờ chỉ dùng 1 tiếng lẻ:
     - `t - 0.15s` (`A6`): `whoosh` vung tay (`-11 dB`)
     - `t + 0.00s` (`A2`): `bonk_head / punch / face_slap` sắc giòn (`-5 dB`)
     - `t + 0.00s` (`A8`): `low_thud` lực trầm tạo sức nặng (`-6.5 dB`)
5. **Chiều sâu không gian cho chuyển động:** Cảnh chạy từ xa lại gần (như `footsteps_run`) dùng `fadeInSec = 0.8s–1.0s` để tiếng bước chân lớn dần theo khoảng cách.

---

## 3. Luật Nhịp Điệu, Khoảng Thở & Hard Music Cut (Hillier Smith / MrBeast Rule)

1. **Khoảng thở SFX (Negative Space):** Không nhồi SFX đều khắp 100% số shot. Ở các đoạn chuyển nhịp vui vẻ/đời thường hoặc lén lút, cố tình để **3–5 giây không SFX** để tai người xem nghỉ và làm cú nổ tiếp theo có sức nặng gấp đôi.
2. **Chiến lược Hard Music Cut (Ngắt nhạc tạo cú sốc/hài):**
   - **Flashback / Quay ngược thời gian:** Cắt nhạc Hook (`fadeOut 0.15s`) + `Tape Rewind` (`0.65s`) → thả nhạc hồi 1 sau cú tua băng.
   - **Lật mặt / Đổi âm mưu:** Cắt nhạc dịu + `Record Scratch` (`0.55s`) → thả nhạc rón rén/đi trộm.
   - **Cao trào bắt quả tang:** **Cắt nhạc về im lặng tuyệt đối (`3–12 giây`)** ngay frame nhân vật sững người + `Record Scratch` → để tiếng đồ rơi, quát mắng và tiếng lắc đạo cụ vang lên sắc lẹm giữa khoảng lặng → **Drop nhạc hành động/hài** đúng frame lao vào đánh.
   - **Cú kết bị bắt / Twist:** Cắt nhạc rượt đuổi → `Police Siren` + `Dun Dun Dun` + `Sad Trombone` ngay trước `Fade to Black`.
3. **Cắm Sequence Markers trên Premiere Pro** tại tất cả các điểm Hard Music Cut & BGM Drop để dễ duyệt và chỉnh sửa tay.

---

## 4. Luật Lồng Tiếng ADR Chống Cụt Chữ & Khớp Tình Huống (`Zero-Truncation ADR`)

### 4.1. Cấm Tuyệt Đối Lỗi Cắt Cụt Giữa Câu
* **CẤM dùng `silenceremove=stop_periods=1`** (lỗi nghiêm trọng cắt cụt toàn bộ câu thoại ngay sau khoảng nghỉ đầu tiên xuống còn `0.01s–0.75s`).
* **Bộ lọc chuẩn bắt buộc khi xử lý mọi file Voice/TTS:**
  ```text
  silenceremove=start_periods=1:start_duration=0:start_threshold=-50dB,
  areverse,
  silenceremove=start_periods=1:start_duration=0:start_threshold=-50dB,
  areverse,
  apad=pad_dur=0.06,
  afade=t=in:st=0:d=0.01
  ```
  *(Chỉ cắt im lặng chết ở đầu & cuối file, giữ nguyên 100% nhịp ngắt tự nhiên giữa câu + đệm đuôi `60ms` không bao giờ mất âm cuối).*

### 4.2. Căn Thoại Khớp Tình Huống & Khung Thời Gian (`Fit-to-Shot Gate`)
1. **Đọc hình trước khi chốt câu thoại:** Kiểm tra trực tiếp trên contact sheet xem nhân vật đang ở một mình hay với ai, cầm/xoa bộ phận nào (tay vs chân), giây nào mới đổi sắc mặt hoặc mở miệng — tuyệt đối không cho thoại bắt đầu sớm trước khi nhân vật kịp nhìn thấy tình huống.
2. **Phân vai giọng cố định (`edge-tts` / ElevenLabs) & chống đọc sai tên:**
   - `Rumi` (`en-US-EmmaNeural`, `+4Hz`) — viết phiên âm `"Roomy"` khi gọi tên.
   - `Mira` (`en-US-AriaNeural`, `+2Hz`) — viết phiên âm `"Meera"` khi gọi tên.
   - `Jinu` (`en-US-AndrewNeural`, bình thường `+0Hz` / hoảng-giận `+4Hz`).
   - `Police` (`en-US-ChristopherNeural`, `-4Hz`, trầm uy lực).
3. **Ngưỡng độ dài & tốc độ tự nhiên:**
   - Mọi câu thoại phải kết thúc trước cuối shot (hoặc trước cú đập lớn) ít nhất **`+0.07s` margin** (0% tràn đè câu tiếp theo).
   - Giữ tốc độ đọc tự nhiên (`+4%` đến `+16%`). Nếu câu dài hơn khung hình → **rút gọn bớt 1–3 từ cho súc tích** thay vì ép tốc độ lên `+30%` gây nghe gấp.
4. **Quy tắc chống khóa file Windows khi cập nhật live vào Premiere Pro:**
   - Khi tạo lại bộ voice lúc Premiere Pro đang mở project, luôn xuất sang thư mục phiên bản mới (VD `kbXX_voices_v2/`) và import vào Bin mới (`01_AI_Voice_A1_Pro`) để tránh lỗi `EACCES` và tránh Premiere đọc cache độ dài cũ bị cụt.
5. **Tự động De-clash `A5` & Re-duck `A4`:** Ngay sau khi thay `A1`, bắt buộc xóa mọi Emote `A5` trùng giờ với `A1` và chạy lại `applyAutoDucking` trên `A4` (`normalDb: -16`, `duckedDb: -23`, `fadeSec: 0.22`).

---

## 5. Cổng Kiểm Định Trước Xuất & Mastering `-14.0 LUFS`

1. **Quét file SFX lỗi trước khi dựng:** Chặn mọi file SFX bị cắt cụt `< 0.15s` và các file liên tục (`heartbeat`, `police_siren`, `footsteps`, `phone_dial`, `stomach_growl`) bị ngắn `< 1.0s`; khôi phục từ kho gốc `audio_catalog.json`.
2. **Kiểm tra Overlap trên Premiere Pro:** Đảm bảo `0` overlap trên `A1–A8` (BGM cắt sạch tại ranh giới, Ambience bake 1 file liền trên `A7`, SFX đánh chồng tự động đẩy sang `A8`).
3. **Mastering chuẩn YouTube:**
   - **Khi xuất qua FFmpeg (8 Submix Stems 32-bit float):** Chạy 2-pass `loudnorm=I=-14.0:TP=-1.0:LRA=8.0:linear=true`, giữ hình gốc `-c:v copy` (0% giảm nét).
   - **Khi xuất trực tiếp từ Premiere Pro:** Trong **Window → Audio Track Mixer**, gắn **Hard Limiter** (`Maximum Amplitude = -1.0 dB`, `Input Boost = +3.5 dB`) trên cột **`Mix` (Master)** và **Parametric EQ** (`-3 dB @ 2.2 kHz`) trên cột **`A4` (BGM)**.
   - **Mục tiêu đo `ebur128`:** `I = -14.0 LUFS ± 0.7 LU`, `True Peak <= -0.8 dBTP`, `LRA = 5.5–8.0 LU`.

---

## 6. Kho Nguồn Học & Tài Nguyên SFX Nâng Cấp Dần

* **Kênh YouTube học tư duy & kỹ thuật:** *Hillier Smith* (Pacing/Hard Cut), *Every Frame a Painting* (Visual Comedy), *Daniel Schiffer* (Micro-SFX & 3-Layer Hit), *Peter McKinnon* (Ambience & Foley), *Film Riot / Marshall McGee* (Live-Action Sound Design), *Premiere Gal / Curtis Judd / Mike Russell* (Premiere Mix & EQ), *Làm Phim Cùng Nam Trịnh / Quạ HD / Trần Mạnh Cường* (Tiếng Việt).
* **Nguồn SFX bổ sung:** *Sonniss GDC Audio Bundles* (Foley AAA miễn phí), *Adobe Free SFX*, *Mixkit / Pixabay* (Cartoon/Transition miễn phí), *Freesound (chỉ lọc CC0)*, *Envato Elements / Artlist / Epidemic Sound / SoundSnap*, *ElevenLabs SFX* (tạo âm độc bản), phần mềm **Soundly** (quản lý & kéo thả trực tiếp kho `10.739` file vào Premiere).

---

## 7. Nhật Ký Cập Nhật Skill (Kaizen Log — Đường Lên 9–10/10)

* **`v2.0 (2026-12-16 — Tập 10: 3/10 → 7/10)`:**
  - Chuyển từ rải SFX theo `%` mù sang kiểm khung hình thật (`2–4 fps`) + bù `Transient Offset`.
  - Nâng cấp kiến trúc `8 Track` (`A1–A8`) chống overlap, thêm lớp `A7` Ambience liền mạch Trong nhà ↔ Ngoài sân và `A8` Layer 2 cho cú đập 3 lớp.
  - Áp dụng `3–4 cú Hard Music Cut` tạo khoảng lặng hài & kịch tính + cắm Marker Timeline.
  - Khắc phục triệt để lỗi cụt thoại `silenceremove=stop_periods=1` → chuẩn hóa quy trình `Zero-Truncation ADR` (37/37 câu tròn chữ, khớp tình huống, auto de-clash `A5`, auto re-duck `A4`, master chuẩn `-14.0 LUFS`).
* **Hướng nâng cấp tiếp theo (`7/10 → 9/10`, sẽ cập nhật ở các tập tới):**
  - [ ] Nâng cấp giọng nhân vật sang **ElevenLabs Voice Acting** (có biểu cảm la hét, thì thầm, cười thật hơn Edge TTS).
  - [ ] Đồng bộ **nhịp cắt hình + điểm rơi beat nhạc (Cut on Beat)** cho các đoạn hành động/rượt đuổi và bổ sung hiệu ứng **Punch-in Zoom / Camera Shake / White Flash** trên `V1/V2` đúng frame va chạm.
  - [ ] Xây bộ Preset **Audio Track Mixer (.prfpset)** lưu sẵn EQ/Compressor/Reverb/Limiter trực tiếp trong Premiere Pro.
  - [ ] Nâng cấp cảnh AI placeholder (như cảnh cảnh sát cuối tập) sang clip chuyển động mượt kèm SFX môi trường khớp hành động.
