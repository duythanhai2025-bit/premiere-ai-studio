import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx
from mcp.server.mcpserver import MCPServer

BRIDGE_URL = os.environ.get("PREMIERE_BRIDGE_URL", "http://127.0.0.1:8765").rstrip("/")
mcp = MCPServer("premiere-pro-ai")


async def _get(path: str, timeout: float = 30.0) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=timeout) as client:
        r = await client.get(f"{BRIDGE_URL}{path}")
        return r.json()


async def _post(path: str, payload: Dict[str, Any], timeout: float = 120.0) -> Dict[str, Any]:
    async with httpx.AsyncClient(timeout=timeout) as client:
        r = await client.post(f"{BRIDGE_URL}{path}", json=payload)
        if r.status_code >= 400:
            try:
                return {"ok": False, "status": r.status_code, "error": r.json().get("detail", r.text)}
            except Exception:
                return {"ok": False, "status": r.status_code, "error": r.text}
        return r.json()


@mcp.tool()
async def premiere_status() -> str:
    """Kiểm tra kết nối giữa Antigravity, Local Bridge, Adobe Premiere Pro, GPU CUDA và MMAudio."""
    try:
        data = await _get("/api/health", timeout=10.0)
        return json.dumps(data, ensure_ascii=False, indent=2)
    except Exception as e:
        return json.dumps(
            {
                "ok": False,
                "error": f"Không kết nối được Local Bridge tại {BRIDGE_URL}: {e}. Hãy chạy start_bridge.bat.",
            },
            ensure_ascii=False,
        )


@mcp.tool()
async def premiere_get_project_info() -> str:
    """Đọc toàn bộ danh sách bin, clip, mediaPath, thời lượng và marker của Project Premiere Pro đang mở."""
    res = await _post("/api/premiere/exec", {"action": "getProjectSummary", "payload": {}})
    return json.dumps(res, ensure_ascii=False, indent=2)


@mcp.tool()
async def premiere_get_timeline() -> str:
    """Đọc toàn bộ trạng thái Timeline hiện tại (tracks V1..Vn, A1..An, vị trí clip, In/Out, playhead, markers)."""
    res = await _post("/api/premiere/exec", {"action": "getTimelineState", "payload": {}})
    return json.dumps(res, ensure_ascii=False, indent=2)


@mcp.tool()
async def premiere_get_selected_clips() -> str:
    """Lấy danh sách clip đang được chọn trên Timeline Premiere Pro."""
    res = await _post("/api/premiere/exec", {"action": "getSelectedTimelineClips", "payload": {}})
    return json.dumps(res, ensure_ascii=False, indent=2)


@mcp.tool()
async def premiere_scan_slates(
    folder_path: str,
    model_size: str = "small",
    head_sec: float = 4.2,
    make_storyboards: bool = True,
    force: bool = False,
) -> str:
    """
    Quét tự động toàn bộ thư mục footage quay thô (VD DJI 4K) có đạo diễn hô mã cảnh ở đầu clip ("1.1 diễn", "4.3 diễn")
    bằng Whisper tiếng Việt GPU để map mã phân cảnh, tính điểm cắt đầu sạch (suggested_in_sec), gom take trùng và tạo ảnh lưới storyboard.
    """
    res = await _post(
        "/api/scan-slates",
        {
            "folder_path": folder_path,
            "model_size": model_size,
            "head_sec": head_sec,
            "make_storyboards": make_storyboards,
            "force": force,
        },
        timeout=600.0,
    )
    return json.dumps(res, ensure_ascii=False, indent=2)


@mcp.tool()
async def premiere_analyze_silent_footage(video_paths: List[str], use_gemini: bool = True, force: bool = False) -> str:
    """
    Phân tích danh sách video quay KHÔNG LỜI (tách cảnh PySceneDetect, chấm độ nét/rung/sáng, tạo ảnh storyboard contact-sheet và mô tả hình ảnh).
    Trả về đường dẫn storyboard_path để Antigravity có thể đọc trực tiếp bằng read_file và hiểu rõ từng khung hình.
    """
    res = await _post(
        "/api/analyze-footage",
        {"video_paths": video_paths, "use_gemini": use_gemini, "force": force},
        timeout=300.0,
    )
    return json.dumps(res, ensure_ascii=False, indent=2)


@mcp.tool()
async def premiere_search_audio_library(
    query: str,
    role: str = "",
    limit: int = 15,
    exclude_compilations: bool = True,
) -> str:
    """
    Tìm kiếm siêu tốc trong Kho Âm Thanh Dự Án (audio_catalog.json — >10.000 file SFX, Giọng nhân vật, Nhạc nền Artlist).
    - query: từ khóa tiếng Việt hoặc tiếng Anh (VD: "monster growl", "boing", "punch", "kinh di", "vui tuoi", "female scream").
    - role: tùy chọn lọc theo lớp track: "A1_Voice_Emotes" | "A2_Foley" | "A3_Accent" | "A4_BGM" (để rỗng nếu tìm toàn kho).
    """
    res = await _post(
        "/api/search-audio-library",
        {
            "query": query,
            "role": role,
            "limit": limit,
            "exclude_compilations": exclude_compilations,
        },
        timeout=30.0,
    )
    return json.dumps(res, ensure_ascii=False, indent=2)


@mcp.tool()
async def premiere_add_clip_markers(media_path: str, markers: List[Dict[str, Any]]) -> str:
    """
    Gắn danh sách marker vào 1 clip trong Bin của Premiere Pro.
    Mỗi marker: {"start": 0.0, "end": 4.5, "name": "Cảnh 1.1", "comments": "Góc cận, nét, biểu cảm tốt", "colorIndex": 1}
    """
    res = await _post(
        "/api/premiere/exec",
        {"action": "addClipMarkers", "payload": {"mediaPath": media_path, "markers": markers}},
    )
    return json.dumps(res, ensure_ascii=False, indent=2)


@mcp.tool()
async def premiere_build_rough_cut(
    edits: List[Dict[str, Any]],
    video_track: int = 0,
    start_at: float = 0.0,
    append_to_end: bool = False,
    mute_original_audio: bool = True,
    audio_strip_mode: str = "remove",
    default_scale_pct: Optional[float] = None,
    clear_track_before_build: bool = False,
) -> str:
    """
    Tự động dựng cắt ghép (Rough/Fine Cut) lên Sequence đang mở từ danh sách đoạn cắt theo kịch bản.
    Mỗi phần tử trong edits:
      {"mediaPath": "E:/.../clip.mp4", "inSec": 1.8, "outSec": 5.2, "label": "1.1", "scriptLine": "Lời thoại",
       "scalePct": 60, "fadeInSec": 0.3, "fadeOutSec": 0.3}
    - mute_original_audio=True: tự động xóa/tắt sạch audio gốc DJI đi kèm (không lọt tiếng đạo diễn "1.1 diễn").
    - default_scale_pct: tỷ lệ scale mặc định (VD 50.0 khi đặt footage 4K vào Sequence 1080p, hoặc 62.5 để punch-in 125%).
    """
    payload: Dict[str, Any] = {
        "edits": edits,
        "videoTrack": video_track,
        "startAt": start_at,
        "appendToEnd": append_to_end,
        "muteOriginalAudio": mute_original_audio,
        "audioStripMode": audio_strip_mode,
        "clearTrackBeforeBuild": clear_track_before_build,
    }
    if default_scale_pct is not None:
        payload["defaultScalePct"] = default_scale_pct
    res = await _post(
        "/api/premiere/exec",
        {"action": "buildRoughCut", "payload": payload, "timeout": 120.0},
        timeout=130.0,
    )
    return json.dumps(res, ensure_ascii=False, indent=2)


@mcp.tool()
async def premiere_generate_sfx(
    video_path: str = "",
    in_sec: float = 0.0,
    out_sec: float = 8.0,
    prompt: str = "",
    timeline_start_sec: float = 0.0,
    audio_track: int = 1,
    engine: str = "mmaudio",
    insert_to_premiere: bool = True,
    volume_db: Optional[float] = None,
    fade_in_sec: float = 0.0,
    fade_out_sec: float = 0.0,
) -> str:
    """
    Tạo âm thanh SFX khớp khung hình từ video bằng MMAudio GPU (hoặc tìm trong Kho SFX cá nhân với engine='library')
    và tự động chèn vào Audio Track (0=A1, 1=A2, 2=A3, 3=A4) tại vị trí timeline_start_sec kèm chỉnh volumeDb & fade.
    """
    payload: Dict[str, Any] = {
        "video_path": video_path,
        "in_sec": in_sec,
        "out_sec": out_sec,
        "prompt": prompt,
        "engine": engine,
        "insert_to_premiere": insert_to_premiere,
        "timeline_start_sec": timeline_start_sec,
        "audio_track": audio_track,
        "fade_in_sec": fade_in_sec,
        "fade_out_sec": fade_out_sec,
    }
    if volume_db is not None:
        payload["volume_db"] = volume_db
    res = await _post("/api/generate-sfx", payload, timeout=600.0)
    return json.dumps(res, ensure_ascii=False, indent=2)


@mcp.tool()
async def premiere_insert_audio_clip(
    file_path: str,
    start_sec: float = 0.0,
    audio_track: int = 1,
    bin_name: str = "AI_Audio",
    in_sec: Optional[float] = None,
    out_sec: Optional[float] = None,
    volume_db: Optional[float] = None,
    fade_in_sec: float = 0.0,
    fade_out_sec: float = 0.0,
) -> str:
    """
    Import 1 file âm thanh (.wav/.mp3) vào Bin và chèn lên Audio Track (0=A1 Voice, 1=A2 Foley, 2=A3 Accent, 3=A4 BGM)
    có hỗ trợ cắt đoạn in_sec/out_sec, chỉnh âm lượng volume_db (VD -20 cho BGM) và fade_in_sec/fade_out_sec.
    """
    payload: Dict[str, Any] = {
        "filePath": file_path,
        "startSec": start_sec,
        "audioTrack": audio_track,
        "binName": bin_name,
        "fadeInSec": fade_in_sec,
        "fadeOutSec": fade_out_sec,
    }
    if in_sec is not None and out_sec is not None and out_sec > in_sec:
        payload["inSec"] = in_sec
        payload["outSec"] = out_sec
    if volume_db is not None:
        payload["volumeDb"] = volume_db
    res = await _post("/api/premiere/exec", {"action": "insertAudioClip", "payload": payload})
    return json.dumps(res, ensure_ascii=False, indent=2)


@mcp.tool()
async def premiere_batch_insert_audio(clips: List[Dict[str, Any]]) -> str:
    """
    Chèn hàng loạt nhiều clip Voice / SFX / BGM lên các track A1..A4 trong 1 lần gọi duy nhất.
    Mỗi phần tử trong clips:
      {"filePath": "E:/.../bgm.wav", "startSec": 0.0, "inSec": 0.0, "outSec": 45.0,
       "audioTrack": 3, "binName": "AI_BGM", "volumeDb": -18.0, "fadeInSec": 0.3, "fadeOutSec": 0.5}
    """
    res = await _post(
        "/api/premiere/exec",
        {"action": "batchInsertAudio", "payload": {"clips": clips}, "timeout": 120.0},
        timeout=130.0,
    )
    return json.dumps(res, ensure_ascii=False, indent=2)


@mcp.tool()
async def premiere_apply_auto_ducking(
    voice_track: int = 0,
    bgm_track: int = 3,
    normal_db: float = -14.0,
    ducked_db: float = -21.0,
    fade_sec: float = 0.25,
    merge_gap_sec: float = 0.6,
) -> str:
    """
    Tự động tạo keyframe Auto-Ducking cho toàn bộ nhạc nền trên bgm_track (mặc định A4=3)
    mỗi khi có giọng thoại trên voice_track (mặc định A1=0): hạ mượt từ normal_db xuống ducked_db.
    """
    res = await _post(
        "/api/premiere/exec",
        {
            "action": "applyAutoDucking",
            "payload": {
                "voiceTrack": voice_track,
                "bgmTrack": bgm_track,
                "normalDb": normal_db,
                "duckedDb": ducked_db,
                "fadeSec": fade_sec,
                "mergeGapSec": merge_gap_sec,
            },
        },
        timeout=60.0,
    )
    return json.dumps(res, ensure_ascii=False, indent=2)


@mcp.tool()
async def premiere_mute_or_clear_audio_track(audio_track: int = 0, mode: str = "clear") -> str:
    """Mute ('mute'), bật lại ('unmute') hoặc xóa sạch ('clear') toàn bộ clip trên 1 Audio Track (0=A1..3=A4)."""
    res = await _post(
        "/api/premiere/exec",
        {"action": "muteOrClearAudioTrack", "payload": {"audioTrack": audio_track, "mode": mode}},
    )
    return json.dumps(res, ensure_ascii=False, indent=2)


@mcp.tool()
async def premiere_run_extendscript(code: str) -> str:
    """Chạy đoạn mã ExtendScript (ES3) tùy chỉnh trực tiếp bên trong Adobe Premiere Pro cho các thao tác nâng cao."""
    res = await _post("/api/premiere/exec", {"action": "runCustomScript", "payload": {"code": code}})
    return json.dumps(res, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    mcp.run()
