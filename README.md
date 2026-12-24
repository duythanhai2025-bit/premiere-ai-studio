# Premiere AI Studio — Adobe Premiere Pro 2023+ CEP Bridge & MCP Server

Bộ công cụ kết nối trực tiếp **AI Agent (Antigravity / MCP Clients)** với **Adobe Premiere Pro 2023+** qua kiến trúc **CEP Panel + FastAPI WebSocket Local Bridge + MCP Server**, đi kèm **bộ Skill đạo diễn & dựng phim người thật (`premiere-pro-ai-editor`)**.

---

## Kiến trúc kết nối

```text
AI Agent (Antigravity / MCP Client)
   │  stdio (Model Context Protocol - 15 tools)
   ▼
mcp_server/premiere_mcp_server.py
   │  HTTP REST (127.0.0.1:8765)
   ▼
backend/server.py (FastAPI Local Bridge + Whisper Slate + SceneDetect + MMAudio)
   │  WebSocket (/ws/premiere)
   ▼
cep-extension/ (Adobe CEP Panel "Antigravity AI Studio" + ExtendScript host.jsx)
   │  ExtendScript DOM / QE
   ▼
Adobe Premiere Pro 2023+
```

## Tính năng chính

1. **Điều khiển trực tiếp Premiere Pro qua 15 MCP Tools (`premiere-pro-ai`):**
   - `premiere_status`: Kiểm tra kết nối Local Bridge, CEP Panel Premiere Pro, GPU CUDA và MMAudio.
   - `premiere_get_project_info`: Đọc danh sách Bin, Clip, `mediaPath`, thời lượng và Marker trong Project đang mở.
   - `premiere_get_timeline`: Đọc toàn bộ trạng thái Sequence hiện tại (`V1..Vn`, `A1..An`, In/Out, Playhead, Markers).
   - `premiere_get_selected_clips`: Lấy danh sách clip đang chọn trên Timeline.
   - `premiere_scan_slates`: Dùng Whisper GPU quét tiếng đạo diễn hô mã phân cảnh đầu clip (`"1.1 diễn"`, `"4.3 diễn"`), tự tính điểm cắt `inSec/outSec`, gom nhóm take trùng và tạo ảnh lưới Storyboard.
   - `premiere_analyze_silent_footage`: Tách cảnh bằng PySceneDetect, chấm độ nét/ánh sáng/chuyển động và xuất Storyboard contact-sheet cho footage không lời.
   - `premiere_search_audio_library`: Tìm kiếm nhanh trong kho âm thanh (`audio_catalog.json` hoặc quét thư mục SFX/BGM).
   - `premiere_add_clip_markers`: Gắn Marker mã cảnh và ghi chú chất lượng lên clip trong Bin.
   - `premiere_build_rough_cut`: Dựng tự động Rough/Fine Cut lên Timeline theo danh sách `inSec/outSec`, hỗ trợ tự tắt/gỡ audio gốc hiện trường, chỉnh Scale và cắm Sequence Markers.
   - `premiere_insert_audio_clip` & `premiere_batch_insert_audio`: Import và chèn đơn lẻ hoặc hàng loạt clip Voice/SFX/BGM lên các Audio Track kèm `in_sec/out_sec`, `volume_db`, `fade_in_sec/fade_out_sec`.
   - `premiere_generate_sfx`: Sinh âm thanh Foley/SFX đồng bộ khung hình video bằng **MMAudio Local GPU** (hoặc tìm từ kho SFX) rồi chèn thẳng vào Timeline.
   - `premiere_apply_auto_ducking`: Tự động đánh keyframe hạ nhạc nền (`BGM`) mượt mà mỗi khi có giọng thoại (`Voice`).
   - `premiere_mute_or_clear_audio_track`: Mute, Unmute hoặc xóa sạch clip trên một Audio Track.
   - `premiere_run_extendscript`: Thực thi mã ExtendScript (ES3) tùy chỉnh trực tiếp trong Premiere Pro.
2. **Panel AI nhúng ngay trong Premiere Pro (`Window → Extensions → Antigravity AI Studio`):**
   - Chat AI trực tiếp không cần rời Premiere Pro (khi cấu hình `GEMINI_API_KEY` trong tab Cài đặt), nạp kịch bản `.txt/.md/.srt/.docx`, phân tích footage không lời và sinh Auto SFX.
3. **Bộ Skill Đạo Diễn & Thiết Kế Âm Thanh 8 Track (`skills/premiere-pro-ai-editor/`):**
   - Quy trình 6 bước dựng video live-action từ footage thô tới bản Master `-14.0 LUFS`, thiết kế âm thanh 5 lớp trên 8 track (`A1–A8`) chống đè clip và `Zero-Truncation ADR`.

---

## Yêu cầu hệ thống

- **Hệ điều hành:** Windows 10/11 (PowerShell 5.1+)
- **Adobe Premiere Pro:** 2023 trở lên (CSXS 9–12)
- **Python:** 3.10 – 3.12
- **FFmpeg & FFprobe:** Đã cài và có sẵn trong `PATH`
- *(Tùy chọn)* **NVIDIA GPU (CUDA)** cho Whisper quét slate tốc độ cao và MMAudio tạo SFX khớp hình.

---

## Hướng dẫn cài đặt (4 bước)

### Bước 1: Cài đặt thư viện Python
```powershell
git clone https://github.com/duythanhai2025-bit/premiere-ai-studio.git
cd premiere-ai-studio
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

### Bước 2: Cài đặt CEP Extension vào Adobe Premiere Pro
```powershell
powershell -ExecutionPolicy Bypass -File .\install_cep.ps1
```
*(Script sẽ tự bật `PlayerDebugMode` cho CSXS.9–12 và đồng bộ `cep-extension/` vào `%APPDATA%\Adobe\CEP\extensions\com.antigravity.premiere.ai`).*

### Bước 3: Cài đặt Skill & Kết nối MCP với Antigravity
```powershell
powershell -ExecutionPolicy Bypass -File .\install_skill.ps1
```
Sau đó mở file cấu hình MCP (`~/.gemini/config/mcp_config.json`) và dán đoạn cấu hình mà script vừa in ra (hoặc xem mẫu tại `mcp_config.example.json`).

### Bước 4 *(Tùy chọn)*: Cài đặt môi trường GPU cho MMAudio
Nếu muốn tự sinh tiếng động Foley/SFX từ hình ảnh video bằng GPU NVIDIA:
```powershell
powershell -ExecutionPolicy Bypass -File .\install_mmaudio.ps1
```

---

## Cách sử dụng hằng ngày

1. **Bật Local Bridge:** Nháy đúp `start_bridge.bat` (hoặc chạy `python -m uvicorn backend.server:app --host 127.0.0.1 --port 8765`), giữ tiến trình chạy ở cổng `127.0.0.1:8765`.
2. **Mở Panel trong Premiere Pro:**
   - Khởi động Adobe Premiere Pro, mở Project & Sequence cần dựng.
   - Vào **Window → Extensions → Antigravity AI Studio**.
   - Khi góc trên Panel hiển thị **`Bridge: Live`** (màu xanh lá), Premiere Pro đã thông kết nối WebSocket với Bridge.
3. **Ra lệnh dựng từ Antigravity (qua MCP `premiere-pro-ai`)** hoặc thao tác trực tiếp ngay trên các tab **Chat AI / Video / Auto SFX** của Panel trong Premiere Pro.

---

## Cấu trúc thư mục

```text
premiere-ai-studio/
├── backend/                     # FastAPI Local Bridge (port 8765), Slate Scanner, Video Analyzer, SFX Engine
├── cep-extension/               # Adobe CEP Extension Panel + ExtendScript (host.jsx)
├── mcp_server/                  # MCP Server (premiere_mcp_server.py - 15 tools)
├── skills/
│   └── premiere-pro-ai-editor/  # Skill quy trình dựng Live-Action & Sound Design 8 Track (-14 LUFS)
├── .env.example                 # Mẫu biến môi trường (không chứa khóa API)
├── mcp_config.example.json      # Mẫu cấu hình kết nối MCP Client
├── install_cep.ps1              # Cài đặt / cập nhật CEP Panel vào Premiere Pro
├── install_skill.ps1            # Cài đặt Skill & in cấu hình MCP chuẩn theo đường dẫn máy
├── install_mmaudio.ps1          # Cài đặt môi trường GPU riêng (.venv) cho MMAudio
├── requirements.txt             # Danh sách thư viện Python cho Bridge & MCP
└── start_bridge.bat             # Khởi động nhanh Local Bridge Server
```

## Giấy phép

Phát hành theo giấy phép [MIT License](./LICENSE).
