# Live-Action Editing Playbook (Chuẩn Kênh `lý diệu anh` — Global Kids/Family Action & Comedy)

Tài liệu tham chiếu chuẩn kỹ thuật dựng phim người thật quay không thoại gốc (hoặc quay có slate tiếng Việt) trên **Adobe Premiere Pro**, đúc kết từ phân tích đo đạc trực tiếp video top 1 (`-DHh9j3b2I8`, 448K views) và các video top khác trên kênh.

---

## 1. Thông Số Timeline & Kiến Trúc Track Chuẩn Premiere Pro

- **Sequence Preset:** `1920x1080` hoặc `2560x1440` · **`30 fps`** (`29.97` hoặc `30.00`) · Audio `48000 Hz Stereo`.
- **Nguyên tắc Footage 4K 59.94fps:** Khi đưa clip 4K 59.94fps lên Sequence 1080p/1440p 30fps:
  - Dùng `Set to Frame Size` (KHÔNG dùng `Scale to Frame Size` để giữ nguyên độ nét 4K gốc khi phóng to).
  - Cho phép **Punch-in / Digital Zoom `115% – 145%`** để tạo góc cận bổ sung từ cảnh trung mà không vỡ nét.
  - Cho phép **Slow-Motion `50%`** mượt tuyệt đối ở khoảnh khắc va chạm, nhảy vồ, trượt ngã, giật mình.
- **Quy ước Track bắt buộc (8 track chuẩn):**
  - **`V1` — Main Cut:** Footage chính sau khi đã cắt sạch đầu/đuôi slate. **MUTE / XÓA 100% AUDIO GỐC CỦA FOOTAGE.**
  - **`V2` — Visual Enhancers:** Insert/B-Roll đè, Split-Screen nửa khung hình, White Flash (Adjustment/Color Matte trắng 3–6 frame), Dark Vignette (cảnh kinh dị), Sticker hoạt hình tối giản (nhánh Comedy: tim hồng, vệt giật mình — chỉ hiện 1–2s, **0% chữ/phụ đề cứng**).
  - **`A1` — Character Voice / ADR (Tiếng Anh):** Lồng tiếng nhân vật (đóng vai biểu cảm + tiếng thở, hét, cười, cảm thán *"Huh?"*, *"Whoa!"*, *"Help me!"*).
  - **`A2` — Micro-Foley & Action SFX:** Tiếng động thật khớp từng hành động (bước chân, mở cửa, va chạm, xé giấy, lau bàn, đồ vật rơi, tiếng gầm quái vật) — tạo bằng **MMAudio GPU** hoặc từ **Kho SFX**.
  - **`A3` — Cartoon & Horror Accent SFX:** Tiếng nhấn cảm xúc & chuyển cảnh (*Whoosh, Bass Boom, Braaam, Riser, Heartbeat, Boing, Slide Whistle, Comic Slap, Record Scratch, Pop*).
  - **`A4` — Adaptive Mood BGM:** Nhạc nền thay đổi lập tức theo tâm trạng từng phân đoạn (không dùng 1 bài suốt tập).

---

## 2. Giai Đoạn Tiền Kỳ Tự Động: Auto-Slate Mapping (Dành Cho Footage Có Đạo Diễn Hô Số Cảnh)

Với các bộ footage quay dạng từng cú máy ngắn (như DJI Osmo Pocket 3 trong `kb10`), đầu mỗi clip thường có tiếng hô mã phân cảnh (`"1.1 diễn"`, `"2.3 diễn"`, `"4.3 diễn"`).

1. **Quét Slate hàng loạt:** Chạy Whisper tiếng Việt (model `small`/`medium`) chỉ trên **4 giây đầu** và **3 giây cuối** mỗi file `.MP4` → trích ra:
   - `scene_code`: mã phân cảnh (VD `1.1`, `4.3`).
   - `action_start_sec`: mốc kết thúc chữ `"diễn"` + `0.15s` → đây là điểm `inSec` ban đầu (bỏ sạch tiếng hô và lúc diễn viên đứng chờ).
   - `tail_noise_sec`: mốc phát hiện tiếng đạo diễn hô cắt/bình luận ở cuối clip → cắt `outSec` trước mốc này tối thiểu `0.2s`.
2. **Lọc Take trùng:** Nếu một mã cảnh có nhiều clip quay lại (VD 3 clip đều hô `"4.3 diễn"`), mở ảnh storyboard so sánh cả 3 take → **ưu tiên take cuối cùng** nếu biểu cảm tốt và nét/ít rung hơn.
3. **Khớp Kịch Bản Phân Cảnh:** Map danh sách clip đã lọc 1-1 với bảng phân cảnh kịch bản. Ghi lại mọi cảnh thiếu/thừa trước khi dựng.

---

## 3. Công Thức Cấu Trúc & Nhịp Cắt Cảnh (Pacing Blueprint)

### 3.1. Thời lượng chuẩn
- **Tập đơn chuẩn:** `3:20 – 5:30` (điểm ngọt nhất `~4:00 – 4:30`).
- **Không intro logo dài dòng, không outro kéo dài.** Vào thẳng hình/tiếng ở giây `0.0`.

### 3.2. Cấu trúc 5 Hồi (5-Beat Arc)
1. **Beat 0 — Cold-Open Flash-Forward Hook (`0:00 – 0:11`):**
   - *Nhánh Horror / Drama / Action:* Cắt đúng **8–12 giây cao trào giật gân/sốc nhất ở cuối tập** đặt ngay đầu video. Kết thúc bằng **Dip to Black `0.3s`** hoặc **White Flash `0.2s` + Impact Boom** trước khi vào Beat 1.
   - *Nhánh Comedy thuần:* Bỏ Flash-Forward nếu không có cú sốc mạnh; vào thẳng hành động gây tò mò trong **2–3 giây đầu** kèm SFX hoạt hình sống động.
2. **Beat 1 — Setup / Inciting Incident (`0:12 – 0:50`):** Vào tình huống đời thường hoặc xung đột mở màn ngay lập tức.
3. **Beat 2 — Escalation & Conflict (`0:50 – 2:30`):** Liên tục xoay vòng 3 loại góc máy: **Action (Toàn/Trung)** ↔ **Insert (Cận đạo cụ/manh mối)** ↔ **Reaction (Cận mặt biểu cảm)**.
4. **Beat 3 — Climax & False Relief (`2:30 – 3:40`):** Cao trào giải quyết / chiến đấu / kế hoạch thành công giả.
5. **Beat 4 — Final Twist / Punchline (`3:40 – 4:15`):** Insert cận manh mối quyết định → Cú lật bất ngờ (nếu nhánh Horror thì nối vòng tròn về đúng cảnh Hook mở đầu) → **Fade to Black `0.5s`** dứt khoát.

### 3.3. Bảng Nhịp Cắt Cảnh (Shot Duration Targets)

| Loại Cảnh | Thời lượng mục tiêu | Kỹ thuật cắt |
| :--- | :--- | :--- |
| **Setup / Diễn tiến bình thường** | `3.0s – 5.5s` (tối đa `7s` nếu có thoại/hành động liên tục) | Hard cut trên động tác (*Cut on Action*). Nếu góc giữ `>5s`, cân nhắc punch-in nhẹ `100% → 115%`. |
| **Insert cận đạo cụ / manh mối** (vết cắn, tay khóa cửa, hóa đơn, vũ khí, ngăn kéo tiền) | **`0.8s – 2.5s`** | Cắt gọn ngay khi mắt người xem kịp nhận diện vật thể. |
| **Reaction cận mặt / Shot–Reverse-Shot** | **`1.0s – 2.2s`** | Luôn cắt phản ứng ngay sau hành động/câu nói gây sốc. |
| **Hành động / Rượt đuổi / Giằng co / Jumpscare** | **`0.3s – 1.4s`** | Cắt dồn tốc độ cao, phối hợp camera shake + flash trắng + impact SFX. |
| **Split-Screen 50/50** (nhánh Comedy 2 phòng song song) | `4.0s – 15.0s` | Chia khung trái/phải có đường kẻ trắng mỏng `4px`, chuyển bằng Whip-pan/Slide. |

### 3.4. Quy tắc Chuyển Cảnh (Transitions)
- **90% là Hard Cut** dứt khoát.
- **Dip to Black (`0.3s – 0.5s`):** CHỈ dùng khi kết thúc Hook, chuyển sang bối cảnh/thời điểm lớn mới, và kết thúc tập.
- **White Flash (`0.15s – 0.25s`, 4–7 frames):** Dùng ở cú Jumpscare, biến hình, hoặc cú đánh cực mạnh kèm *Boom/Impact*.
- **Whip-Pan / Slide (`0.25s – 0.35s`) + *Whoosh*:** Dùng ở nhánh Comedy khi nhảy qua lại giữa 2 địa điểm song song.

---

## 4. Quy Chuẩn Lồng Tiếng (Voice / ADR) & Bảng Map SFX / BGM

### 4.1. Luật Lồng Tiếng Tiếng Anh (ADR) Không Lỗi Phát Âm
- Giữ cố định 1 giọng cho mỗi nhân vật xuyên suốt toàn kênh:
  - **Rumi:** Giọng nữ trẻ, sáng, biểu cảm mạnh khi sợ/vui.
  - **Mira:** Giọng nữ cá tính, nhanh nhẹn, tinh nghịch/quyết liệt.
  - **Jinu:** Giọng nam trẻ, ấm nhưng dễ hoảng/hài hước.
  - **Abby / Monster / Zombie:** Giọng nam trầm hoặc biến dạng gầm rú (pitch `-3` đến `-5 semitones` + reverb nhẹ).
- **Chống lỗi AI đọc sai tên nhân vật (Vượt chuẩn team hiện tại):** Khi gửi text cho TTS/ElevenLabs, dùng phiên âm chuẩn để tránh đọc lệch thành *Sumi/Yumi/Tino/Myra*:
  - `Rumi` → kiểm tra phát âm `/ˈruːmi/` (nếu TTS hay đọc sai, test `"Roomy"`).
  - `Jinu` → `/ˈdʒiːnuː/` (test `"Jee-noo"`).
  - `Mira` → `/ˈmiːrə/` (test `"Meera"`).
  - `Abby` → `/ˈæbi/`.
- **Mật độ thoại & tiếng cảm thán:** Câu thoại ngắn gọn (`3–10 từ`), dễ hiểu với khán giả nhỏ tuổi toàn cầu. Trong các đoạn nhân vật không nói câu dài, **bắt buộc chèn tiếng phi ngôn ngữ** (thở hổn hển, la hét, cười, *"Huh?"*, *"Whoa!"*, *"Ouch!"*, *"Shhh!"*, *"Mmm!"*).

### 4.2. Bảng Map Hành Động → SFX (`A2` + `A3`) & Mood BGM (`A4`)

| Tình huống / Hành động trên hình | `A2` Foley / Action SFX (MMAudio / Library) | `A3` Accent / Cartoon SFX | `A4` Mood BGM |
| :--- | :--- | :--- | :--- |
| **Chạy trốn / Rượt đuổi** | Fast footsteps on concrete, panting breath | Suspense whoosh, rapid heartbeat | Epic Action Percussion + Fast Strings |
| **Quái vật xuất hiện / Jumpscare** | Deep monster roar/growl, door slam | Loud Bass Braaam + Violin Screech + Impact | Horror Tense Drone → Action Explosion |
| **Đấm / Đá / Đánh nhau / Ngã** | Heavy punch, slap, body thud, furniture crash | Comic slap / Whoosh / Dizzy spin (khi bị đánh văng) | High-energy Chase / Battle Drums |
| **Rón rén / Lén mở tủ, ngăn kéo** | Slow footsteps, wooden drawer/door creak | Sneaky pizzicato plucks, soft ticking | Stealth / Creepy Suspense Pizzicato |
| **Phát hiện manh mối** (vết cắn, hóa đơn, đồ bị mất) | Paper rustle / gasp | Dramatic Reveal Boom / Low Sting | Sudden drop → Tense Dark Strings |
| **Đời thường / Hài hước / Khám bệnh / Bày trò** | Squeak wipe, plastic rustle, footsteps | Boing, Pop, Slide whistle, Yahoo!, Sparkle | Playful Marimba / Ukulele / Comedy Pizzicato |
| **Giật mình / Ngơ ngác / Bị bắt gặp** | Sharp inhale gasp | Record scratch (ngắt nhạc!) + "Huh?" / Question boing | Tạm ngắt BGM `0.5–1.0s` rồi đổi sang bài mới |
| **Buồn / Bị mắng / Đau khổ** | Soft sobbing, sigh | Subtle low transition whoosh | Emotional Sad Piano / Soft Cello |

### 4.3. Tiêu Chuẩn Mix Âm Thanh (Target `-14 LUFS`)
- **Luật 0 Giây Im Lặng:** Mọi giây từ `0:00` đến sát điểm Fade Out cuối đều phải có BGM hoặc Ambience/Foley chạy nền. (Chỉ được ngắt BGM tối đa `0.4–0.8s` khi dùng cú *Record Scratch* hoặc *Jumpscare Breath* để tạo độ giật!).
- **Tỷ lệ âm lượng các Track:**
  - `A1` (Voice / Screams): Đỉnh rõ nhất, nén nhẹ (`Compressor`), mục tiêu **`-12` đến `-14 LUFS`** (Peak `-1 dBFS`).
  - `A2` (Foley / Action): **`-6 dB` đến `-2 dB`** so với Voice (tiếng đấm, quái vật gầm có thể ngang Voice).
  - `A3` (Accent / Cartoon SFX): **`-4 dB` đến `-1 dB`** (đủ giòn, rõ nhịp nhưng không vỡ tiếng).
  - `A4` (BGM): **Auto-Ducking theo Voice** — khi có Voice hạ xuống **`-20 dB` đến `-23 dB`**; khi không có Voice (chạy rượt đuổi/hành động câm) đẩy lên **`-13 dB` đến `-16 dB`**; luôn có `Constant Power` crossfade `0.3–0.5s` khi chuyển bài nhạc!
- **Master Output:** Integrated Loudness **`-14.0 LUFS ± 0.5 LU`**, True Peak **`<= -0.5 dBTP`**.

---

## 5. Cổng QC 10 Tiêu Chí (Đạt Chuẩn Vượt Team Trước Khi Xuất File)

1. [ ] **0% tiếng đạo diễn / tạp âm hiện trường lọt vào:** Đã cắt sạch đầu/đuôi slate (`"1.1 diễn"`) và mute/xóa hoàn toàn audio gốc của toàn bộ clip quay.
2. [ ] **Hook 10–12 giây đầu khóa chân ngay lập tức:** Mở đầu bằng Flash-Forward Climax (Horror/Drama) hoặc hành động mạnh (Comedy), không intro chết.
3. [ ] **Nhịp cắt đạt chuẩn:** Trung vị shot `<= 3.5s`, có đủ xen kẽ `Action / Insert / Reaction`, cảnh đánh nhau/rượt đuổi cắt `0.4–1.4s`.
4. [ ] **Sạch 100% chữ/phụ đề cứng:** Không chèn caption rác phá bố cục khán giả quốc tế.
5. [ ] **Phát âm tên nhân vật chuẩn 100%:** Rumi, Jinu, Mira, Abby đọc nhất quán từ đầu đến cuối.
6. [ ] **Đủ 4 lớp âm thanh (`A1–A4`):** Có Voice/Cảm thán + Foley khớp khung hình + Cartoon/Horror Accent SFX + BGM đổi mood.
7. [ ] **0 giây audio trống chết:** Không có khoảng lặng vô ý; chuyển mood BGM có SFX dẫn (*whoosh/boom/record scratch*).
8. [ ] **Auto-Ducking rõ thoại:** BGM tự hạ khi có Voice, đẩy lên ở đoạn hành động không lời.
9. [ ] **Loudness đạt chuẩn YouTube:** Integrated `-14.0 LUFS ± 1.0`, không clip/rè tiếng.
10. [ ] **Thời lượng & Cú kết gọn gàng:** Tập đơn `3:20 – 5:30`, kết thúc bằng Twist/Punchline + Fade to Black dứt khoát.
