import json
import math
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT_DIR = Path(__file__).resolve().parent.parent
SLATE_CACHE_DIR = ROOT_DIR / "workspace_cache" / "slates"
SLATE_CACHE_DIR.mkdir(parents=True, exist_ok=True)

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".mxf", ".avi", ".mts"}

VN_NUMS = {
    "không": "0", "khong": "0",
    "một": "1", "mot": "1", "mốt": "1",
    "hai": "2",
    "ba": "3",
    "bốn": "4", "bon": "4", "tư": "4",
    "năm": "5", "nam": "5", "lăm": "5",
    "sáu": "6", "sau": "6",
    "bảy": "7", "bay": "7", "bẩy": "7",
    "tám": "8", "tam": "8",
    "chín": "9", "chin": "9",
    "mười": "10", "muoi": "10",
}


def _probe_video_basic(video_path: Path) -> Dict[str, Any]:
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate:format=duration",
        "-of", "json",
        str(video_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        return {"width": 0, "height": 0, "fps": 30.0, "duration": 0.0}
    try:
        data = json.loads(proc.stdout)
        st = (data.get("streams") or [{}])[0]
        fmt = data.get("format") or {}
        fr = st.get("r_frame_rate", "30/1")
        if "/" in fr:
            n, d = fr.split("/", 1)
            fps = float(n) / max(1.0, float(d))
        else:
            fps = float(fr)
        return {
            "width": int(st.get("width") or 0),
            "height": int(st.get("height") or 0),
            "fps": round(fps, 3),
            "duration": round(float(fmt.get("duration") or 0.0), 3),
        }
    except Exception:
        return {"width": 0, "height": 0, "fps": 30.0, "duration": 0.0}


def _parse_scene_code(text: str) -> str:
    if not text:
        return ""
    s = text.lower().strip()
    # Replace Vietnamese spoken "chấm" / "phẩy" between numbers
    s_norm = re.sub(r"\b(chấm|cham|phẩy|phay|gạch|gach)\b", ".", s)
    # Direct numeric pattern like 1.1, 4.3, 10.2, 1-1
    m = re.search(r"\b(\d{1,2})\s*[.,\-]\s*(\d{1,2})\b", s_norm)
    if m:
        return f"{int(m.group(1))}.{int(m.group(2))}"
    # Spoken Vietnamese numbers like "bốn chấm ba" -> "4.3"
    tokens = re.findall(r"[a-zà-ỹ0-9.]+", s_norm)
    converted = [VN_NUMS.get(tok, tok) for tok in tokens]
    joined = " ".join(converted)
    m2 = re.search(r"\b(\d{1,2})\s*\.\s*(\d{1,2})\b", joined)
    if m2:
        return f"{int(m2.group(1))}.{int(m2.group(2))}"
    m3 = re.search(r"\b(?:cảnh|canh|phân cảnh|scene|số|so)\s*(\d{1,2})\b", joined)
    if m3:
        return str(int(m3.group(1)))
    return ""


def _extract_audio_snippet(video_path: Path, out_wav: Path, start_sec: float = 0.0, dur_sec: float = 4.2) -> bool:
    cmd = [
        "ffmpeg", "-y",
        "-ss", f"{max(0.0, start_sec):.2f}",
        "-i", str(video_path),
        "-t", f"{dur_sec:.2f}",
        "-vn", "-ac", "1", "-ar", "16000", "-acodec", "pcm_s16le",
        str(out_wav),
    ]
    proc = subprocess.run(cmd, capture_output=True)
    return proc.returncode == 0 and out_wav.exists() and out_wav.stat().st_size > 1000


def _make_slate_storyboards(items: List[Dict[str, Any]], out_dir: Path, cols: int = 4, rows: int = 5) -> List[str]:
    per_page = cols * rows
    pages = math.ceil(len(items) / per_page)
    cw, ch = 400, 225
    paths = []
    try:
        font = ImageFont.truetype("arial.ttf", 16)
    except Exception:
        font = ImageFont.load_default()

    for p in range(pages):
        chunk = items[p * per_page : (p + 1) * per_page]
        actual_rows = math.ceil(len(chunk) / cols)
        canvas = Image.new("RGB", (cols * cw, actual_rows * ch), (18, 18, 22))
        draw = ImageDraw.Draw(canvas)
        for idx, it in enumerate(chunk):
            r, c = divmod(idx, cols)
            x0, y0 = c * cw + 2, r * ch + 2
            cap = cv2.VideoCapture(it["video_path"])
            nframes = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
            mid_sec = (it["suggested_in_sec"] + it["duration"]) / 2.0
            target_f = min(max(0, int(mid_sec * fps)), max(0, nframes - 1))
            cap.set(cv2.CAP_PROP_POS_FRAMES, target_f)
            ok, fr = cap.read()
            cap.release()
            if ok and fr is not None:
                im = Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB)).resize((cw - 4, ch - 4), Image.Resampling.LANCZOS)
                canvas.paste(im, (x0, y0))
            sc_tag = it["scene_code"] or "???"
            short_name = Path(it["filename"]).stem[-12:]
            label = f"[{sc_tag}] {short_name} | in={it['suggested_in_sec']:.1f}s / {it['duration']:.1f}s"
            draw.rectangle([x0, y0, x0 + cw - 4, y0 + 24], fill=(0, 0, 0))
            color = (100, 255, 160) if it["scene_code"] else (255, 180, 90)
            draw.text((x0 + 6, y0 + 4), label, fill=color, font=font)
        out_p = out_dir / f"slate_storyboard_p{p + 1:02d}.jpg"
        canvas.save(out_p, quality=86)
        paths.append(str(out_p))
    return paths


def scan_folder_slates(
    folder_path: str,
    model_size: str = "small",
    head_sec: float = 4.2,
    make_storyboards: bool = True,
    force: bool = False,
) -> Dict[str, Any]:
    """
    Quét toàn bộ clip quay thô trong 1 thư mục, dùng Whisper tiếng Việt GPU đọc tiếng đạo diễn hô
    mã phân cảnh ở đầu clip (VD: "1.1 diễn", "4.3 diễn") để tự động:
    - Map mã phân cảnh (`scene_code`)
    - Tính điểm cắt đầu sạch (`suggested_in_sec` sau chữ "diễn")
    - Gom nhóm các take trùng mã cảnh (`takes_by_scene`)
    - Xuất ảnh lưới Storyboard để AI nhìn hình chọn take đẹp nhất.
    """
    folder = Path(folder_path)
    if not folder.exists() or not folder.is_dir():
        raise FileNotFoundError(f"Thư mục không tồn tại: {folder_path}")

    safe_key = re.sub(r"[^a-zA-Z0-9]+", "_", folder.name).strip("_") or "footage"
    out_dir = SLATE_CACHE_DIR / safe_key
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_json = out_dir / "slate_map.json"

    if cache_json.exists() and not force:
        return json.loads(cache_json.read_text(encoding="utf-8"))

    video_files = sorted(
        p for p in folder.iterdir()
        if p.is_file() and p.suffix.lower() in VIDEO_EXTS
    )
    if not video_files:
        raise RuntimeError(f"Không tìm thấy file video nào trong {folder_path}")

    import torch
    import whisper

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = whisper.load_model(model_size, device=device)

    clips_data: List[Dict[str, Any]] = []
    takes_by_scene: Dict[str, List[str]] = {}

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        for idx, vp in enumerate(video_files, 1):
            meta = _probe_video_basic(vp)
            wav_p = tmp / f"head_{idx:04d}.wav"
            ok_wav = _extract_audio_snippet(vp, wav_p, 0.0, min(head_sec, max(1.0, meta["duration"])))

            raw_text = ""
            scene_code = ""
            in_sec = 0.0
            if ok_wav:
                res = model.transcribe(
                    str(wav_p),
                    language="vi",
                    word_timestamps=False,
                    condition_on_previous_text=False,
                    initial_prompt="1.1 diễn, 1.2 diễn, 2.1 diễn, 4.3 diễn, bắt đầu diễn",
                    fp16=(device == "cuda"),
                )
                raw_text = (res.get("text") or "").strip()
                scene_code = _parse_scene_code(raw_text)

                # Use first slate segment end timestamp (much faster on Windows without Triton DTW)
                cue_end = 0.0
                for seg in res.get("segments") or []:
                    stxt = (seg.get("text") or "").strip().lower()
                    if any(k in stxt for k in ["diễn", "dien", "diên", "duyên", "bắt đầu", "action"]) or _parse_scene_code(stxt):
                        cue_end = max(cue_end, float(seg.get("end") or 0.0))
                        break
                if cue_end > 0.0:
                    in_sec = round(min(meta["duration"] - 0.5, min(cue_end + 0.15, 3.6)), 2)
                    in_sec = max(0.0, in_sec)

            # Default safe tail trim (0.3s) to avoid camera-stop shake
            out_sec = round(max(in_sec + 0.5, meta["duration"] - 0.3), 2) if meta["duration"] > 1.0 else meta["duration"]

            entry = {
                "index": idx,
                "filename": vp.name,
                "video_path": str(vp),
                "width": meta["width"],
                "height": meta["height"],
                "fps": meta["fps"],
                "duration": meta["duration"],
                "slate_text": raw_text,
                "scene_code": scene_code,
                "suggested_in_sec": in_sec,
                "suggested_out_sec": out_sec,
            }
            clips_data.append(entry)
            if scene_code:
                takes_by_scene.setdefault(scene_code, []).append(vp.name)

    storyboards = _make_slate_storyboards(clips_data, out_dir) if make_storyboards else []

    result = {
        "ok": True,
        "folder": str(folder),
        "device": device,
        "model_size": model_size,
        "total_clips": len(clips_data),
        "detected_slates_count": sum(1 for c in clips_data if c["scene_code"]),
        "unique_scenes_count": len(takes_by_scene),
        "takes_by_scene": takes_by_scene,
        "storyboards": storyboards,
        "cache_file": str(cache_json),
        "clips": clips_data,
    }
    cache_json.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result
