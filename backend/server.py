import asyncio
import json
import os
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import torch
from docx import Document
from dotenv import dotenv_values, set_key
from fastapi import FastAPI, File, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from backend.sfx_engine import generate_or_find_sfx, mmaudio_status, search_sfx_library
from backend.slate_scanner import scan_folder_slates
from backend.video_analyzer import analyze_videos, get_cached_index

ENV_FILE = ROOT_DIR / ".env"
if not ENV_FILE.exists():
    ENV_FILE.write_text(
        "GEMINI_API_KEY=\nGEMINI_MODEL=gemini-2.5-flash\nSFX_LIBRARY_DIR=\nMMAUDIO_VARIANT=large_44k_v2\n",
        encoding="utf-8",
    )


def get_cfg(key: str, default: str = "") -> str:
    vals = dotenv_values(ENV_FILE)
    return (vals.get(key) or os.environ.get(key) or default).strip()


app = FastAPI(title="Antigravity Premiere Pro AI Bridge", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class PremiereBridgeHub:
    def __init__(self) -> None:
        self.active_ws: Optional[WebSocket] = None
        self.pending: Dict[str, asyncio.Future] = {}

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.active_ws = ws

    def disconnect(self, ws: WebSocket) -> None:
        if self.active_ws is ws:
            self.active_ws = None
        for fut in list(self.pending.values()):
            if not fut.done():
                fut.set_exception(RuntimeError("Premiere Pro panel disconnected"))
        self.pending.clear()

    def resolve(self, req_id: str, result: Any) -> None:
        fut = self.pending.pop(req_id, None)
        if fut and not fut.done():
            fut.set_result(result)

    async def exec_action(self, action: str, payload: Optional[Dict[str, Any]] = None, timeout: float = 30.0) -> Dict[str, Any]:
        if not self.active_ws:
            return {
                "ok": False,
                "error": "Premiere Pro panel chưa kết nối. Hãy mở Window > Extensions > Antigravity AI Studio trong Premiere Pro.",
            }
        req_id = str(uuid.uuid4())
        loop = asyncio.get_running_loop()
        fut = loop.create_future()
        self.pending[req_id] = fut
        try:
            await self.active_ws.send_json({"type": "exec", "id": req_id, "action": action, "payload": payload or {}})
            return await asyncio.wait_for(fut, timeout=timeout)
        except asyncio.TimeoutError:
            self.pending.pop(req_id, None)
            return {"ok": False, "error": f"Timeout khi gọi Premiere Pro action '{action}'."}
        except Exception as e:
            self.pending.pop(req_id, None)
            return {"ok": False, "error": str(e)}


hub = PremiereBridgeHub()


@app.websocket("/ws/premiere")
async def premiere_ws_endpoint(ws: WebSocket):
    await hub.connect(ws)
    try:
        while True:
            data = await ws.receive_json()
            if data.get("type") == "result" and data.get("id"):
                hub.resolve(data["id"], data.get("result"))
    except WebSocketDisconnect:
        hub.disconnect(ws)
    except Exception:
        hub.disconnect(ws)


@app.get("/api/health")
async def health():
    cuda_ok = torch.cuda.is_available()
    gpu_name = torch.cuda.get_device_name(0) if cuda_ok else None
    return {
        "ok": True,
        "premiere_connected": hub.active_ws is not None,
        "cuda": cuda_ok,
        "gpu_name": gpu_name,
        "gemini_key_configured": bool(get_cfg("GEMINI_API_KEY")),
        "gemini_model": get_cfg("GEMINI_MODEL", "gemini-2.5-flash"),
        "sfx_library_dir": get_cfg("SFX_LIBRARY_DIR", ""),
        "mmaudio": mmaudio_status(),
        "cached_footage_count": len(get_cached_index()),
    }


class SettingsPayload(BaseModel):
    gemini_api_key: Optional[str] = None
    gemini_model: Optional[str] = None
    sfx_library_dir: Optional[str] = None
    mmaudio_variant: Optional[str] = None


@app.post("/api/settings")
async def save_settings(body: SettingsPayload):
    if body.gemini_api_key:
        set_key(str(ENV_FILE), "GEMINI_API_KEY", body.gemini_api_key)
    if body.gemini_model:
        set_key(str(ENV_FILE), "GEMINI_MODEL", body.gemini_model)
    if body.sfx_library_dir is not None:
        set_key(str(ENV_FILE), "SFX_LIBRARY_DIR", body.sfx_library_dir)
    if body.mmaudio_variant:
        set_key(str(ENV_FILE), "MMAUDIO_VARIANT", body.mmaudio_variant)
    return {"ok": True}


class ExecPayload(BaseModel):
    action: str
    payload: Dict[str, Any] = {}
    timeout: float = 30.0


@app.post("/api/premiere/exec")
async def premiere_exec(body: ExecPayload):
    return await hub.exec_action(body.action, body.payload, timeout=body.timeout)


@app.post("/api/upload-script")
async def upload_script(file: UploadFile = File(...)):
    raw = await file.read()
    name = file.filename or "script.txt"
    ext = Path(name).suffix.lower()
    if ext == ".docx":
        tmp = ROOT_DIR / "workspace_cache" / f"upload_{uuid.uuid4().hex}.docx"
        tmp.write_bytes(raw)
        try:
            doc = Document(str(tmp))
            text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
        finally:
            tmp.unlink(missing_ok=True)
    else:
        text = raw.decode("utf-8", errors="replace")
    return {"ok": True, "filename": name, "text": text}


class AnalyzePayload(BaseModel):
    video_paths: List[str]
    use_gemini: bool = True
    force: bool = False


@app.post("/api/analyze-footage")
async def api_analyze_footage(body: AnalyzePayload):
    api_key = get_cfg("GEMINI_API_KEY")
    model_name = get_cfg("GEMINI_MODEL", "gemini-2.5-flash")
    results = await asyncio.to_thread(
        analyze_videos,
        body.video_paths,
        body.use_gemini,
        api_key,
        model_name,
        body.force,
    )
    return {"ok": True, "results": results}


@app.get("/api/footage-index")
async def api_footage_index():
    return {"ok": True, "items": get_cached_index()}


class ScanSlatesPayload(BaseModel):
    folder_path: str
    model_size: str = "small"
    head_sec: float = 4.2
    make_storyboards: bool = True
    force: bool = False


@app.post("/api/scan-slates")
async def api_scan_slates(body: ScanSlatesPayload):
    try:
        res = await asyncio.to_thread(
            scan_folder_slates,
            body.folder_path,
            body.model_size,
            body.head_sec,
            body.make_storyboards,
            body.force,
        )
        return res
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


class SearchAudioPayload(BaseModel):
    query: str
    role: str = ""
    limit: int = 15
    library_dir: str = ""
    exclude_compilations: bool = True


@app.post("/api/search-audio-library")
async def api_search_audio_library(body: SearchAudioPayload):
    lib_dir = body.library_dir or get_cfg("SFX_LIBRARY_DIR", "")
    matches = await asyncio.to_thread(
        search_sfx_library,
        lib_dir,
        body.query,
        body.limit,
        body.role,
        body.exclude_compilations,
    )
    return {"ok": True, "library_dir": lib_dir, "count": len(matches), "matches": matches}


class SfxPayload(BaseModel):
    video_path: str = ""
    in_sec: float = 0.0
    out_sec: float = 8.0
    prompt: str = ""
    engine: str = "mmaudio"
    insert_to_premiere: bool = True
    timeline_start_sec: float = 0.0
    audio_track: int = 1
    volume_db: Optional[float] = None
    fade_in_sec: float = 0.0
    fade_out_sec: float = 0.0


@app.post("/api/generate-sfx")
async def api_generate_sfx(body: SfxPayload):
    try:
        res = await asyncio.to_thread(
            generate_or_find_sfx,
            body.video_path,
            body.in_sec,
            body.out_sec,
            body.prompt,
            body.engine,
            get_cfg("SFX_LIBRARY_DIR", ""),
            get_cfg("MMAUDIO_VARIANT", "large_44k_v2"),
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    inserted = False
    insert_result = None
    if body.insert_to_premiere and hub.active_ws:
        ins_payload: Dict[str, Any] = {
            "filePath": res["audio_path"],
            "startSec": body.timeline_start_sec,
            "audioTrack": body.audio_track,
            "binName": "AI_SFX",
            "fadeInSec": body.fade_in_sec,
            "fadeOutSec": body.fade_out_sec,
        }
        if body.volume_db is not None:
            ins_payload["volumeDb"] = body.volume_db
        insert_result = await hub.exec_action("insertAudioClip", ins_payload)
        inserted = bool(insert_result.get("ok"))

    res["inserted"] = inserted
    res["insert_result"] = insert_result
    return res


class ChatPayload(BaseModel):
    message: str
    history: List[Dict[str, str]] = []
    script_name: str = ""
    script_text: str = ""
    premiere_context: Optional[Dict[str, Any]] = None


@app.post("/api/chat")
async def api_chat(body: ChatPayload):
    api_key = get_cfg("GEMINI_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=400,
            detail="Chưa nhập GEMINI_API_KEY trong tab Cài đặt. Bạn có thể dán Gemini API Key (miễn phí tại aistudio.google.com) hoặc chat trực tiếp qua Antigravity MCP!",
        )

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    model_name = get_cfg("GEMINI_MODEL", "gemini-2.5-flash")
    tool_logs: List[str] = []

    # Define tool schemas for Gemini function calling inside Premiere Pro
    tool_decls = [
        types.FunctionDeclaration(
            name="get_project_summary",
            description="Đọc danh sách toàn bộ bin, clip, mediaPath, sequence trong Project Premiere Pro hiện tại.",
            parameters=types.Schema(type="OBJECT", properties={}),
        ),
        types.FunctionDeclaration(
            name="get_timeline_state",
            description="Đọc trạng thái chi tiết các track video/audio, vị trí clip và marker trên Timeline hiện tại.",
            parameters=types.Schema(type="OBJECT", properties={}),
        ),
        types.FunctionDeclaration(
            name="get_selected_timeline_clips",
            description="Lấy danh sách clip video đang được người dùng chọn trên Timeline.",
            parameters=types.Schema(type="OBJECT", properties={}),
        ),
        types.FunctionDeclaration(
            name="analyze_silent_footage",
            description="Phân tích video quay không lời (tách cảnh, chấm độ nét/rung, mô tả hình ảnh từng đoạn) từ danh sách đường dẫn mediaPath.",
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "video_paths": types.Schema(type="ARRAY", items=types.Schema(type="STRING")),
                },
                required=["video_paths"],
            ),
        ),
        types.FunctionDeclaration(
            name="add_clip_markers",
            description="Gắn danh sách marker mô tả cảnh vào 1 clip trong Project Premiere Pro.",
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "mediaPath": types.Schema(type="STRING"),
                    "markers": types.Schema(
                        type="ARRAY",
                        items=types.Schema(
                            type="OBJECT",
                            properties={
                                "start": types.Schema(type="NUMBER"),
                                "end": types.Schema(type="NUMBER"),
                                "name": types.Schema(type="STRING"),
                                "comments": types.Schema(type="STRING"),
                            },
                        ),
                    ),
                },
                required=["mediaPath", "markers"],
            ),
        ),
        types.FunctionDeclaration(
            name="build_rough_cut",
            description="Dựng nháp tự động: xếp các đoạn In/Out của footage lên Timeline active theo thứ tự kịch bản và gắn marker lời dẫn.",
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "videoTrack": types.Schema(type="INTEGER"),
                    "startAt": types.Schema(type="NUMBER"),
                    "edits": types.Schema(
                        type="ARRAY",
                        items=types.Schema(
                            type="OBJECT",
                            properties={
                                "mediaPath": types.Schema(type="STRING"),
                                "clipName": types.Schema(type="STRING"),
                                "inSec": types.Schema(type="NUMBER"),
                                "outSec": types.Schema(type="NUMBER"),
                                "label": types.Schema(type="STRING"),
                                "scriptLine": types.Schema(type="STRING"),
                            },
                        ),
                    ),
                },
                required=["edits"],
            ),
        ),
        types.FunctionDeclaration(
            name="generate_and_insert_sfx",
            description="Tạo âm thanh SFX khớp khung hình bằng MMAudio GPU (hoặc tìm trong Kho SFX) và chèn thẳng vào Audio Track trên Timeline Premiere Pro.",
            parameters=types.Schema(
                type="OBJECT",
                properties={
                    "video_path": types.Schema(type="STRING"),
                    "in_sec": types.Schema(type="NUMBER"),
                    "out_sec": types.Schema(type="NUMBER"),
                    "prompt": types.Schema(type="STRING"),
                    "timeline_start_sec": types.Schema(type="NUMBER"),
                    "audio_track": types.Schema(type="INTEGER"),
                    "engine": types.Schema(type="STRING"),
                },
                required=["prompt"],
            ),
        ),
    ]

    async def run_tool(name: str, args: Dict[str, Any]) -> Any:
        tool_logs.append(f"{name}")
        if name == "get_project_summary":
            return await hub.exec_action("getProjectSummary", {})
        if name == "get_timeline_state":
            return await hub.exec_action("getTimelineState", {})
        if name == "get_selected_timeline_clips":
            return await hub.exec_action("getSelectedTimelineClips", {})
        if name == "analyze_silent_footage":
            paths = args.get("video_paths") or []
            res = await asyncio.to_thread(analyze_videos, paths, True, api_key, model_name, False)
            return {"ok": True, "results": res}
        if name == "add_clip_markers":
            return await hub.exec_action("addClipMarkers", args)
        if name == "build_rough_cut":
            return await hub.exec_action("buildRoughCut", args)
        if name == "generate_and_insert_sfx":
            try:
                sfx = await asyncio.to_thread(
                    generate_or_find_sfx,
                    args.get("video_path", ""),
                    float(args.get("in_sec", 0.0)),
                    float(args.get("out_sec", 8.0)),
                    args.get("prompt", ""),
                    args.get("engine", "mmaudio"),
                    get_cfg("SFX_LIBRARY_DIR", ""),
                    get_cfg("MMAUDIO_VARIANT", "large_44k_v2"),
                )
                ins = await hub.exec_action(
                    "insertAudioClip",
                    {
                        "filePath": sfx["audio_path"],
                        "startSec": float(args.get("timeline_start_sec", 0.0)),
                        "audioTrack": int(args.get("audio_track", 1)),
                        "binName": "AI_SFX",
                    },
                )
                return {"sfx": sfx, "insert": ins}
            except Exception as e:
                return {"ok": False, "error": str(e)}
        return {"ok": False, "error": f"Unknown tool: {name}"}

    system_prompt = (
        "Bạn là Trợ lý Đạo diễn & Editor AI nhúng trực tiếp bên trong Adobe Premiere Pro 2023 (Antigravity AI Studio).\n"
        "Trả lời bằng tiếng Việt ngắn gọn, rõ ràng, thực chiến.\n"
        "Bạn có quyền gọi các tool để đọc Project/Timeline, phân tích video quay không lời, gắn Marker, dựng nháp Rough Cut theo kịch bản, và tự tạo SFX bằng MMAudio rồi chèn vào track Audio.\n"
        "Luôn dùng dữ liệu thật từ Premiere Pro và bộ chỉ mục footage, không bịa đường dẫn file."
    )

    context_chunks = []
    if body.script_text:
        context_chunks.append(f"[KỊCH BẢN ĐÃ NẠP: {body.script_name}]\n{body.script_text[:12000]}")
    cached_idx = get_cached_index()
    if cached_idx:
        compact_idx = [
            {"filename": c.get("filename"), "video_path": c.get("video_path"), "summary": c.get("summary"), "scenes": c.get("scenes", [])[:12]}
            for c in cached_idx[:15]
        ]
        context_chunks.append("[FOOTAGE KHÔNG LỜI ĐÃ PHÂN TÍCH]\n" + json.dumps(compact_idx, ensure_ascii=False))
    if body.premiere_context:
        context_chunks.append("[TRẠNG THÁI PREMIERE HIỆN TẠI]\n" + json.dumps(body.premiere_context, ensure_ascii=False)[:10000])

    contents: List[Any] = []
    for h in body.history[-8:]:
        role = "user" if h.get("role") == "user" else "model"
        contents.append(types.Content(role=role, parts=[types.Part.from_text(text=h.get("text", ""))]))

    user_full = body.message
    if context_chunks:
        user_full = "\n\n".join(context_chunks) + "\n\n[YÊU CẦU CỦA NGƯỜI DÙNG]\n" + body.message
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_full)]))

    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        tools=[types.Tool(function_declarations=tool_decls)],
        temperature=0.3,
    )

    reply_text = ""
    for _ in range(6):
        resp = await asyncio.to_thread(client.models.generate_content, model=model_name, contents=contents, config=config)
        cand = resp.candidates[0] if resp.candidates else None
        if not cand or not cand.content:
            break
        contents.append(cand.content)
        fn_calls = [p.function_call for p in cand.content.parts if p.function_call]
        if not fn_calls:
            reply_text = resp.text or ""
            break
        fn_response_parts = []
        for fc in fn_calls:
            out = await run_tool(fc.name, dict(fc.args or {}))
            fn_response_parts.append(
                types.Part.from_function_response(name=fc.name, response={"result": out})
            )
        contents.append(types.Content(role="user", parts=fn_response_parts))

    return {"ok": True, "reply": reply_text or "Đã thực thi xong yêu cầu trên Premiere Pro.", "tool_logs": tool_logs}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend.server:app", host="127.0.0.1", port=8765, reload=False)
