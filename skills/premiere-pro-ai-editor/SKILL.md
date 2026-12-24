---
name: premiere-pro-ai-editor
description: Preset điều khiển trực tiếp Adobe Premiere Pro 2023+ (CEP Panel + Local Bridge + MCP) để dựng hoàn thiện video quay người thật theo kịch bản phân cảnh — bao gồm tự động đọc slate mã cảnh ("1.1 diễn"), phân tích footage bằng storyboard/Vision, dựng cắt ghép nhịp cao chuẩn kênh live-action (như lý diệu anh), lồng tiếng ADR, tạo SFX khớp hình bằng MMAudio GPU, ghép nhạc nền đổi mood và mix chuẩn -14 LUFS. Kích hoạt khi người dùng nhắc tới Premiere Pro, dựng video người thật từ footage quay sẵn, ghép kịch bản phân cảnh vào timeline, thêm voice/SFX/BGM, hoặc tinh chỉnh kỹ năng edit Premiere.
---

# Antigravity × Adobe Premiere Pro AI Director & Editor

Skill chuẩn điều khiển **Adobe Premiere Pro 2023+** để biến footage quay người thật + kịch bản phân cảnh thành video hoàn thiện đạt chất lượng ngang (và mượt hơn) team sản xuất thực chiến.

> **Tài liệu chuẩn phong cách dựng & âm thanh (BẮT BUỘC ĐỌC khi dựng video live-action):**
> 1. `references/live_action_editing_playbook.md` *(Nhịp cắt, cấu trúc 5 hồi, kịch bản quay)*
> 2. `references/pro_sound_design_5_layers.md` *(Chuẩn v2.0: 8 Track âm thanh chống đè clip, khóa khung hình & Transient Offset, Hard Music Cut, Zero-Truncation ADR & Master -14 LUFS)*

---

## 1. Hạ Tầng, Kho Tài Nguyên & Thành Phần Kết Nối
- **Dự án Bridge & CEP:** `<PATH_TO_PREMIERE_AI_STUDIO>` (CEP cài đặt tại `%APPDATA%\Adobe\CEP\extensions\com.antigravity.premiere.ai`)
- **Kho Âm Thanh Chuẩn 4 Lớp Dự Án:** `<PATH_TO_AUDIO_LIBRARY>` (`audio_catalog.json` đánh chỉ mục >10.700 file từ Artlist BGM + SFX + Giọng nhân vật SFX, với 2.257 file tinh tuyển gắn Hardlink theo 4 lớp track `01_A1` → `04_A4` + `05_Generated_AI_Voice_SFX`).
- **Local Bridge Server (`127.0.0.1:8765`):** chạy `python -m uvicorn backend.server:app --host 127.0.0.1 --port 8765` (từ thư mục `premiere-ai-studio`, `IsDaemon: true`) hoặc `start_bridge.bat`.
- **CEP Extension Panel trong Premiere Pro:** `Window > Extensions > Antigravity AI Studio` (tự kết nối WebSocket tới Local Bridge).
- **MCP Server (`premiere-pro-ai` v2.0):**
  - *Kết nối & Đọc:* `premiere_status`, `premiere_get_project_info`, `premiere_get_timeline`, `premiere_get_selected_clips`.
  - *Phân tích Footage & Kho Âm Thanh:* `premiere_scan_slates` (Whisper GPU đọc slate `"1.1 diễn"` + xuất storyboard), `premiere_analyze_silent_footage`, `premiere_search_audio_library` (tìm nhanh trong 10.700+ file theo tag/role), `premiere_add_clip_markers`.
  - *Dựng Hình & Âm Thanh 4 Lớp:* `premiere_build_rough_cut` (hỗ trợ `mute_original_audio=True`, `default_scale_pct`, `fadeInSec/fadeOutSec`), `premiere_insert_audio_clip` (hỗ trợ `in_sec/out_sec`, `volume_db`, `fade_in_sec/fade_out_sec`), `premiere_batch_insert_audio`, `premiere_generate_sfx` (MMAudio GPU / Library), `premiere_apply_auto_ducking`, `premiere_mute_or_clear_audio_track`, `premiere_run_extendscript`.
- **MMAudio Local GPU (RTX 3060 12GB):** `tools/MMAudio/.venv` (tự sinh Foley/SFX đồng bộ từng khung hình video).

---

## 2. Quy Trình 6 Bước Hoàn Thiện Video Quay Người Thật Trên Premiere Pro

### Bước 0: Kiểm Tra Kết Nối & Thiết Lập Sequence Chuẩn
1. Gọi `premiere_status`. Nếu Bridge chưa chạy → khởi động nền bằng `run_command` (`IsDaemon: true`).
2. Nếu `premiere_connected` là `false` → hướng dẫn người dùng mở Premiere Pro, tạo/mở Sequence chuẩn **`1920x1080` hoặc `2560x1440` @ `30 fps`** (`48kHz stereo`), và bật **`Window > Extensions > Antigravity AI Studio`**.
3. Đọc `references/live_action_editing_playbook.md` để khóa cấu trúc track, nhịp cắt và bảng map âm thanh phù hợp nhánh thể loại (**Horror/Action** vs **Comedy/Daily Drama**).

### Bước 1: Quét Footage Thô, Auto-Slate Mapping & Xem Hình Bằng Thị Giác
1. Kiểm tra file quay bằng `ffprobe` (độ phân giải, fps — đặc biệt lưu ý footage DJI `4K 59.94fps` cho phép punch-in `115–145%` và slow-mo `50%` trên timeline `30fps`).
2. **Nhận diện Slate tự động (nếu footage quay theo từng phân cảnh có hô số cảnh như `"1.1 diễn"`, `"4.3 diễn"`):**
   - Dùng Whisper tiếng Việt quét `4s` đầu & `3s` cuối mỗi clip để tự động trích `scene_code`, điểm bắt đầu hành động (`inSec` = sau chữ `"diễn"` + `0.15s`), và phát hiện tiếng đạo diễn hô cắt cuối clip (`outSec`).
   - Nhóm các take trùng mã cảnh để chọn take tốt nhất.
3. **Xem hình trực tiếp bằng Storyboard (không tốn API ngoài):**
   - Gọi `premiere_analyze_silent_footage` hoặc tạo ảnh lưới storyboard (`4x5` ô/trang gắn tên file + timestamp), sau đó dùng **`read_file` tự xem trực tiếp** biểu cảm, độ nét, góc máy (`Wide`, `Medium`, `Close-up`, `Insert`), hành động và đạo cụ.
4. Gọi `premiere_add_clip_markers` để gắn nhãn mã cảnh + chất lượng shot lên clip trong Bin của Premiere.

### Bước 2: Lập Kịch Bản Dựng Chi Tiết (Edit Decision List — EDL)
1. Đối chiếu **Kịch bản phân cảnh** ↔ **Danh mục footage đã lọc take** ↔ **File Voice/ADR (nếu có sẵn)**.
2. Xây dựng bảng dựng (EDL) tuân thủ 5 nguyên tắc cốt lõi:
   - **Cold-Open Hook (`0:00–0:11`):** Với nhánh Horror/Drama/Action, cắt 8–12s cao trào sốc nhất (thường ở cuối tập) đặt lên đầu + Dip to Black `0.3s` (hoặc White Flash + Boom). Với nhánh Comedy, mở thẳng hành động hài trong 2–3s đầu.
   - **Nhịp cắt biến thiên:** Setup `3.0–5.5s` · Insert cận đạo cụ/manh mối `0.8–2.5s` · Reaction cận mặt `1.0–2.2s` · Action/Jumpscare `0.3–1.4s` (trung vị toàn tập `<= 3.5s`).
   - **Cut on Action:** Luôn cắt vào/ra trên chuyển động, xóa sạch đoạn đứng chờ trước `"diễn"` và đoạn xả vai cuối clip.
   - **Chuyển cảnh sạch:** 90% Hard Cut; Dip to Black chỉ dùng chuyển Hồi/Bối cảnh; White Flash (`0.2s`) dùng cho Jumpscare/Biến hình; Whip-pan/Split-screen dùng cho nhánh Comedy.
   - **0% phụ đề/chữ rác trên màn hình** (trừ khi người dùng yêu cầu riêng) để tối ưu khán giả toàn cầu.

### Bước 3: Dựng Hình & Mute Audio Gốc Trên Premiere Pro (`V1`, `V2`)
1. Gọi `premiere_build_rough_cut(edits=[...], video_track=0)` để xếp toàn bộ `V1` theo đúng `inSec/outSec` kèm Sequence Markers ghi chú mã phân cảnh & lời thoại.
2. **Xử lý sạch Audio gốc của footage (Bắt buộc với video dubbing):** Dùng `premiere_run_extendscript` để mute track audio gốc đi kèm footage (hoặc unlink & xóa phần audio gốc của các clip DJI trên `A1`) nhằm đảm bảo **0% tiếng đạo diễn/tạp âm hiện trường lọt vào bản dựng**.
3. Dùng `premiere_run_extendscript` tinh chỉnh hình ảnh nâng cao khi cần:
   - Áp `Set to Frame Size` cho footage 4K trên timeline 1080p/1440p.
   - Áp Digital Zoom/Punch-in (`Scale 115–140%`) cho cảnh trung kéo dài hoặc cú nhấn cảm xúc.
   - Chèn `White Flash`, `Dip to Black`, `Split-Screen` (track `V2` Crop 50%), hoặc `Slow-Motion 50%` trên clip 60fps.

### Bước 4: Thiết Kế & Xếp Âm Thanh Chuẩn 5 Lớp Trên 8 Track (`A1` → `A8`)
Đọc và tuân thủ đầy đủ `references/pro_sound_design_5_layers.md` (v2.0 — đã nâng cấp từ thực chiến Tập 10):
1. **Kiểm khung hình thật trước khi đặt tiếng:** Xuất contact sheet `2–4 fps` gắn timestamp của `V1`, tự xem bằng `read_file` để chốt mốc giây va chạm/biểu cảm thật. **CẤM rải SFX theo tỷ lệ `%` mù.**
2. **`A1` — Zero-Truncation ADR (`audio_track=0`):**
   - Tạo câu thoại ngắn gọn, khớp chính xác hành động/biểu cảm trên hình, tốc độ tự nhiên (`+4%` đến `+16%`), dư lề `>= +0.07s` trước cuối shot.
   - **CẤM `silenceremove=stop_periods=1`** (gây cụt chữ). Chỉ dùng lọc đầu–cuối `-50 dB` + đệm đuôi `60ms`. Khi cập nhật live vào Premiere, xuất sang thư mục phiên bản mới (`kbXX_voices_v2/`) + Bin mới để tránh khóa file Windows & cache độ dài cũ.
3. **`A2` & `A8` — Frame-Locked Foley & 3-Layer Impacts (`audio_track=1` & `7`):**
   - Đo & bù `transient_offset` để đỉnh sóng âm đập chính xác `0.00s` vào frame chạm; cú đánh lớn ghép 3 lớp (`Whoosh A6` + `Impact A2` + `Low Thud A8`). Mọi âm đánh chồng đồng thời đẩy sang `A8` để **0% clip bị ghi đè trên Premiere Pro**.
   - Quét chặn mọi file SFX bị cắt lỗi `< 0.15s` (hoặc file liên tục `< 1.0s`) trước khi chèn.
4. **`A3`, `A5`, `A6` — Accent Có Tiết Chế, Emotes De-clash & Transitions (`audio_track=2, 4, 5`):**
   - Giữ khoảng thở `3–5s` không SFX ở đoạn đời thường để tạo độ tương phản.
   - Tự động xóa mọi Emote trên `A5` bị trùng giờ với câu thoại `A1`.
5. **`A4` — Adaptive Mood BGM + Hard Music Cut (`audio_track=3`):**
   - Áp dụng **Hard Music Cut** tại các cú chuyển hồi ức (*Tape Rewind*), lật mặt (*Record Scratch*), bắt quả tang (tắt nhạc tạo khoảng lặng kịch tính rồi Drop nhạc vào cảnh đánh) và cú kết; cắm sẵn **Sequence Markers** tại từng điểm cắt nhạc.
6. **`A7` — Continuous Ambience / Room Tone Bed (`audio_track=6`):**
   - Bake thành **1 file WAV liền mạch duy nhất** crossfade theo bối cảnh Trong nhà ↔ Ngoài sân (`-22 / -33 dB`) để xóa sạch cảm giác "khô phòng thu".

### Bước 5: Mix Âm Thanh Chuẩn `-14.0 LUFS` & Cổng Kiểm Định QC
1. Chạy `premiere_apply_auto_ducking` cho `A4` (BGM) dưới `A1` (Voice) sau khi đã chốt bộ thoại cuối cùng (`normalDb: -16`, `duckedDb: -23`, `fadeSec: 0.22`).
2. Nếu xuất Master qua FFmpeg (8 Submix Stems 32-bit float): khoét Vocal-Pocket EQ (`-3.5 dB @ 2.2 kHz`) trên BGM + Sidechain Ducking mượt (`15ms / 260ms`) + Reverb phòng nhẹ cho Foley trong nhà + **2-pass `loudnorm` (`I = -14.0 LUFS`, `TP = -1.0 dBTP`)**, mux `-c:v copy`.
3. Nếu Export trực tiếp từ Premiere Pro: hướng dẫn/gắn **Hard Limiter (`-1.0 dB`, Boost `+3.5 dB`)** trên cột `Mix` (Audio Track Mixer).
4. Đọc lại toàn bộ timeline qua `premiere_get_timeline` và rà soát đủ **10 tiêu chí QC** + xác nhận 0 clip thoại bị cụt (`min >= 0.7s`), 0 overlap trên `A1–A8`, đạt `-14.0 LUFS ± 0.7 LU`.

---

## 3. Mẫu ExtendScript Thường Dùng (`premiere_run_extendscript`)
*(Luôn viết chuẩn ES3 — dùng `var`, không dùng `let/const`/arrow function để tương thích Premiere Pro 2023+)*:

- **Mute toàn bộ clip audio trên 1 track (VD xóa/tắt tiếng gốc ở `A1` trước khi xếp Voice):**
  ```javascript
  var seq = app.project.activeSequence;
  var tr = seq.audioTracks[0];
  for (var i = 0; i < tr.clips.numItems; i++) { tr.clips[i].disabled = true; }
  "muted " + tr.clips.numItems + " clips on A1";
  ```
- **Chỉnh Volume (dB) cho toàn bộ clip trên track BGM (`A4`, index 3):**
  ```javascript
  var seq = app.project.activeSequence;
  var tr = seq.audioTracks[3];
  var gainLin = Math.pow(10, -20 / 20); // -20 dB
  for (var i = 0; i < tr.clips.numItems; i++) {
    var comps = tr.clips[i].components;
    for (var c = 0; c < comps.numItems; c++) {
      if (comps[c].displayName === "Volume") {
        for (var p = 0; p < comps[c].properties.numItems; p++) {
          if (comps[c].properties[p].displayName === "Level") {
            comps[c].properties[p].setValue(gainLin, true);
          }
        }
      }
    }
  }
  "set BGM level to -20dB";
  ```
