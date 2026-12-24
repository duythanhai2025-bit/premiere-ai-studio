# Premiere AI Studio — Adobe Premiere Pro 2023+ MCP Server & CEP Bridge

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![MCP](https://img.shields.io/badge/MCP-15%20Tools-6f42c1.svg)](./mcp_server/premiere_mcp_server.py)
[![Premiere Pro](https://img.shields.io/badge/Adobe%20Premiere%20Pro-2023%2B%20(CEP%209--12)-9999FF.svg)](./cep-extension/CSXS/manifest.xml)

**[English](#english-documentation) | [Tiếng Việt](#tài-liệu-tiếng-việt)**

---

## English Documentation

**Premiere AI Studio** brings the **Model Context Protocol (MCP)** directly into **Adobe Premiere Pro 2023+**. It connects MCP-compatible AI clients (**Claude Desktop**, **Claude Code**, **Antigravity**, Cursor, etc.) to live Premiere Pro projects and timelines via a three-tier architecture: an **MCP Server**, a **FastAPI WebSocket Local Bridge**, and a native **Adobe CEP Panel + ES3 ExtendScript host**.

### Architecture

```text
MCP Client (Claude Desktop / Claude Code / Antigravity)
   │  stdio (Model Context Protocol — 15 structured tools)
   ▼
mcp_server/premiere_mcp_server.py
   │  HTTP REST (127.0.0.1:8765)
   ▼
backend/server.py (FastAPI Local Bridge + Whisper Slate Scanner + PySceneDetect + MMAudio GPU)
   │  WebSocket (/ws/premiere)
   ▼
cep-extension/ (Adobe CEP Panel "Antigravity AI Studio" + ExtendScript host.jsx)
   │  Premiere Pro DOM / ExtendScript
   ▼
Adobe Premiere Pro 2023+
```

### All 15 MCP Tools (`premiere-pro-ai`)

| Tool | Capability |
| :--- | :--- |
| `premiere_status` | Health check across MCP, Local Bridge, Premiere CEP WebSocket, CUDA GPU, and MMAudio. |
| `premiere_get_project_info` | Inspect open Premiere project bins, clips, media paths, durations, and clip markers. |
| `premiere_get_timeline` | Read full active Sequence state (`V1..Vn`, `A1..An`, clip In/Out points, playhead, sequence markers). |
| `premiere_get_selected_clips` | Return currently selected clips on the Premiere Pro timeline. |
| `premiere_scan_slates` | GPU Whisper spoken-slate scanner — detects spoken scene slates at clip heads, computes clean `inSec/outSec` trim points, groups multi-takes, and generates visual storyboard contact sheets. |
| `premiere_analyze_silent_footage` | Splits silent B-roll/raw footage with PySceneDetect, scores sharpness/motion/exposure, and renders timestamped storyboard sheets for multimodal AI inspection. |
| `premiere_search_audio_library` | Fast indexed & fallback search across local SFX, Foley, character emotes, and BGM libraries. |
| `premiere_add_clip_markers` | Attach scene codes, shot notes, and color-coded markers to clips inside Premiere bins. |
| `premiere_build_rough_cut` | Assemble an automated Rough/Fine Cut onto `V1..Vn` from an Edit Decision List (`inSec/outSec`, scale %, fades, sequence markers, automatic camera-audio stripping). |
| `premiere_insert_audio_clip` | Import and place a single Voice/SFX/BGM clip onto any Audio Track with trim, dB gain, and fades. |
| `premiere_batch_insert_audio` | Batch-import and place dozens of multi-track Voice, Foley, Ambience, and BGM clips in one call. |
| `premiere_generate_sfx` | Synthesize frame-synchronized Foley/SFX from video segments using local **MMAudio GPU** (or library lookup) and insert directly onto the timeline. |
| `premiere_apply_auto_ducking` | Automatically keyframe smooth BGM volume ducking whenever dialogue/ADR is active on the voice track. |
| `premiere_mute_or_clear_audio_track` | Mute, unmute, or clear all clips on a target audio track. |
| `premiere_run_extendscript` | Execute custom ES3 ExtendScript inside Adobe Premiere Pro for advanced timeline manipulation. |

### Quick Start (Windows / Premiere Pro 2023+)

1. **Install Python dependencies:**
   ```powershell
   git clone https://github.com/duythanhai2025-bit/premiere-ai-studio.git
   cd premiere-ai-studio
   python -m pip install -r requirements.txt
   Copy-Item .env.example .env
   ```
2. **Install the Adobe CEP Extension:**
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\install_cep.ps1
   ```
   *(Enables `PlayerDebugMode` for CSXS 9–12 and deploys the extension to `%APPDATA%\Adobe\CEP\extensions\com.antigravity.premiere.ai`).*
3. **Connect to Claude Desktop / Claude Code / MCP Clients:**
   Add `premiere-pro-ai` to your MCP configuration (`claude_desktop_config.json` or `mcp_config.json`):
   ```json
   {
     "mcpServers": {
       "premiere-pro-ai": {
         "command": "python",
         "args": [
           "C:/path/to/premiere-ai-studio/mcp_server/premiere_mcp_server.py"
         ],
         "env": {
           "PREMIERE_BRIDGE_URL": "http://127.0.0.1:8765"
         }
       }
     }
   }
   ```
4. **Launch & Edit:**
   - Start the Local Bridge via `start_bridge.bat` (`http://127.0.0.1:8765`).
   - Open Adobe Premiere Pro → **Window → Extensions → Antigravity AI Studio** (confirm badge shows **`Bridge: Live`**).
   - *(Optional)* Run `install_mmaudio.ps1` to set up an isolated CUDA `.venv` for local video-to-audio Foley synthesis.

### Repository Layout

```text
premiere-ai-studio/
├── backend/                     # FastAPI Local Bridge (port 8765), Slate Scanner, Video Analyzer, SFX Engine
├── cep-extension/               # Adobe CEP Panel UI + Premiere ExtendScript host (host.jsx)
├── mcp_server/                  # Model Context Protocol server (premiere_mcp_server.py — 15 tools)
├── skills/
│   └── premiere-pro-ai-editor/  # Agent editing skill & 8-track (-14 LUFS) live-action sound design playbooks
├── .env.example                 # Environment variable template
├── mcp_config.example.json      # Sample MCP client configuration
├── install_cep.ps1              # One-click CEP extension installer for Premiere Pro 2023+
├── install_skill.ps1            # Agent skill installer & MCP config generator
├── install_mmaudio.ps1          # Optional CUDA environment installer for MMAudio SFX synthesis
├── requirements.txt             # Python dependencies
└── start_bridge.bat             # Local Bridge launcher
```

---

## Tài liệu Tiếng Việt

Bộ công cụ kết nối trực tiếp **AI Agent (Claude Desktop / Claude Code / Antigravity / MCP Clients)** với **Adobe Premiere Pro 2023+** qua kiến trúc **CEP Panel + FastAPI WebSocket Local Bridge + MCP Server**, đi kèm **bộ Skill đạo diễn & dựng phim người thật (`premiere-pro-ai-editor`)**.

### Yêu cầu hệ thống

- **Hệ điều hành:** Windows 10/11 (PowerShell 5.1+)
- **Adobe Premiere Pro:** 2023 trở lên (CSXS 9–12)
- **Python:** 3.10 – 3.12
- **FFmpeg & FFprobe:** Đã cài và có sẵn trong `PATH`
- *(Tùy chọn)* **NVIDIA GPU (CUDA)** cho Whisper quét slate tốc độ cao và MMAudio tạo SFX khớp hình.

### Hướng dẫn cài đặt (4 bước)

#### Bước 1: Cài đặt thư viện Python
```powershell
git clone https://github.com/duythanhai2025-bit/premiere-ai-studio.git
cd premiere-ai-studio
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

#### Bước 2: Cài đặt CEP Extension vào Adobe Premiere Pro
```powershell
powershell -ExecutionPolicy Bypass -File .\install_cep.ps1
```

#### Bước 3: Cài đặt Skill & Kết nối MCP
```powershell
powershell -ExecutionPolicy Bypass -File .\install_skill.ps1
```
Sau đó mở file cấu hình MCP (`claude_desktop_config.json` hoặc `~/.gemini/config/mcp_config.json`) và dán đoạn cấu hình mà script vừa in ra (hoặc xem mẫu tại `mcp_config.example.json`).

#### Bước 4 *(Tùy chọn)*: Cài đặt môi trường GPU cho MMAudio
```powershell
powershell -ExecutionPolicy Bypass -File .\install_mmaudio.ps1
```

### Cách sử dụng hằng ngày

1. **Bật Local Bridge:** Nháy đúp `start_bridge.bat` (cổng `127.0.0.1:8765`).
2. **Mở Panel trong Premiere Pro:** Vào **Window → Extensions → Antigravity AI Studio**. Khi góc trên Panel hiển thị **`Bridge: Live`** (màu xanh lá), Premiere Pro đã thông kết nối WebSocket với Bridge.
3. **Ra lệnh dựng qua MCP (`premiere-pro-ai`)** hoặc thao tác trực tiếp ngay trên các tab **Chat AI / Video / Auto SFX** của Panel trong Premiere Pro.

---

## License

Released under the [MIT License](./LICENSE).
