import hashlib
import json
import math
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np
from PIL import Image, ImageDraw
from scenedetect import ContentDetector, open_video, SceneManager

ROOT_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT_DIR / "workspace_cache" / "analysis"
INDEX_FILE = ROOT_DIR / "workspace_cache" / "footage_index.json"
CACHE_DIR.mkdir(parents=True, exist_ok=True)


def _clip_hash(video_path: str) -> str:
    p = Path(video_path)
    stat = p.stat() if p.exists() else None
    key = f"{str(p).lower()}|{stat.st_size if stat else 0}|{stat.st_mtime_ns if stat else 0}"
    return hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


def _detect_scenes(video_path: str, max_scene_len: float = 8.0) -> List[Dict[str, float]]:
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    duration = total_frames / fps if fps > 0 else 0.0
    cap.release()

    if duration <= 0.1:
        return []

    scenes: List[Dict[str, float]] = []
    try:
        video = open_video(video_path)
        sm = SceneManager()
        sm.add_detector(ContentDetector(threshold=27.0, min_scene_len=int(max(fps * 0.8, 10))))
        sm.detect_scenes(video)
        raw = sm.get_scene_list()
        for start_tc, end_tc in raw:
            s = float(start_tc.get_seconds())
            e = float(end_tc.get_seconds())
            if e - s >= 0.4:
                scenes.append({"start": round(s, 2), "end": round(e, 2)})
    except Exception:
        scenes = []

    if not scenes:
        scenes = [{"start": 0.0, "end": round(duration, 2)}]

    # Subdivide very long continuous shots so silent B-roll is indexed in digestible beats
    refined: List[Dict[str, float]] = []
    for sc in scenes:
        s, e = sc["start"], sc["end"]
        if e - s <= max_scene_len * 1.4:
            refined.append(sc)
        else:
            steps = max(2, int(math.ceil((e - s) / max_scene_len)))
            step_dur = (e - s) / steps
            for i in range(steps):
                refined.append({
                    "start": round(s + i * step_dur, 2),
                    "end": round(min(e, s + (i + 1) * step_dur), 2),
                })

    # Cap to 24 segments per clip to keep storyboard readable
    if len(refined) > 24:
        stride = len(refined) / 24.0
        refined = [refined[int(i * stride)] for i in range(24)]

    return refined


def _extract_shot_metrics_and_frames(
    video_path: str, scenes: List[Dict[str, float]]
) -> tuple[List[Dict[str, Any]], List[Image.Image]]:
    cap = cv2.VideoCapture(video_path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

    enriched: List[Dict[str, Any]] = []
    thumbs: List[Image.Image] = []

    for idx, sc in enumerate(scenes, start=1):
        s, e = sc["start"], sc["end"]
        mid = (s + e) / 2.0
        sample_times = [
            min(e - 0.05, s + (e - s) * 0.2),
            mid,
            max(s + 0.05, s + (e - s) * 0.8),
        ]
        frames_gray = []
        mid_rgb = None
        sharpness_vals = []
        brightness_vals = []

        for t_i, t_sec in enumerate(sample_times):
            cap.set(cv2.CAP_PROP_POS_MSEC, max(0.0, t_sec * 1000.0))
            ok, frame = cap.read()
            if not ok or frame is None:
                continue
            small = cv2.resize(frame, (320, 180))
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            frames_gray.append(gray)
            sharpness_vals.append(float(cv2.Laplacian(gray, cv2.CV_64F).var()))
            brightness_vals.append(float(np.mean(gray)))
            if t_i == 1 or mid_rgb is None:
                mid_rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)

        motion_score = 0.0
        if len(frames_gray) >= 2:
            diffs = [
                float(np.mean(cv2.absdiff(frames_gray[i], frames_gray[i + 1])))
                for i in range(len(frames_gray) - 1)
            ]
            motion_score = sum(diffs) / len(diffs)

        avg_bright = sum(brightness_vals) / len(brightness_vals) if brightness_vals else 0.0
        avg_sharp = sum(sharpness_vals) / len(sharpness_vals) if sharpness_vals else 0.0

        bright_label = "tối" if avg_bright < 65 else ("sáng" if avg_bright > 175 else "cân bằng")
        motion_label = "tĩnh" if motion_score < 6 else ("chuyển động vừa" if motion_score < 18 else "chuyển động mạnh/rung")
        sharp_label = "nét" if avg_sharp >= 85 else ("khá nét" if avg_sharp >= 35 else "hơi mờ")

        enriched.append({
            "scene_index": idx,
            "start": s,
            "end": e,
            "duration": round(e - s, 2),
            "resolution": f"{width}x{height}",
            "fps": round(fps, 2),
            "brightness": bright_label,
            "motion_level": motion_label,
            "sharpness": sharp_label,
            "title": f"Shot {idx} ({motion_label}, {sharp_label})",
            "description": f"Cảnh không lời {s:.1f}s-{e:.1f}s | Ánh sáng: {bright_label} | Chuyển động: {motion_label} | Độ nét: {sharp_label}",
            "suggested_sfx": "",
        })

        if mid_rgb is not None:
            im = Image.fromarray(mid_rgb)
        else:
            im = Image.new("RGB", (320, 180), (24, 24, 28))

        draw = ImageDraw.Draw(im)
        label = f"#{idx} {s:.1f}s-{e:.1f}s"
        draw.rectangle([(0, 0), (155, 22)], fill=(0, 0, 0))
        draw.text((6, 4), label, fill=(255, 230, 80))
        thumbs.append(im)

    cap.release()
    return enriched, thumbs


def _save_storyboard(thumbs: List[Image.Image], out_path: Path) -> str:
    if not thumbs:
        return ""
    cols = min(4, len(thumbs))
    rows = int(math.ceil(len(thumbs) / cols))
    tw, th = 320, 180
    sheet = Image.new("RGB", (cols * tw, rows * th), (16, 16, 20))
    for i, im in enumerate(thumbs):
        r, c = divmod(i, cols)
        sheet.paste(im.resize((tw, th)), (c * tw, r * th))
    sheet.save(out_path, format="JPEG", quality=86)
    return str(out_path)


def _describe_with_gemini(
    storyboard_path: str,
    clip_name: str,
    scenes: List[Dict[str, Any]],
    api_key: str,
    model_name: str = "gemini-2.5-flash",
) -> Optional[Dict[str, Any]]:
    if not api_key or not storyboard_path or not Path(storyboard_path).exists():
        return None
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        img_bytes = Path(storyboard_path).read_bytes()

        prompt = (
            f"Đây là bảng storyboard gồm {len(scenes)} cảnh (đánh số #1 đến #{len(scenes)}) trích từ video quay KHÔNG LỜI tên '{clip_name}'.\n"
            "Hãy phân tích hình ảnh từng ô #1..#N để editor dựng phim theo kịch bản và ghép SFX.\n"
            "Trả về DUY NHẤT JSON hợp lệ theo cấu trúc:\n"
            "{\n"
            '  "summary": "Tóm tắt 1-2 câu về toàn bộ clip (bối cảnh, chủ thể, phong cách)",\n'
            '  "scenes": [\n'
            '    {"scene_index": 1, "title": "Tiêu đề ngắn 3-6 từ", "description": "Mô tả hành động, góc máy (cận/trung/toàn), đối tượng, cảm xúc", "suggested_sfx": "Gợi ý tiếng SFX tiếng Anh ngắn cho MMAudio (VD: footsteps on gravel, soft wind)"}\n'
            "  ]\n"
            "}"
        )

        resp = client.models.generate_content(
            model=model_name,
            contents=[
                types.Part.from_bytes(data=img_bytes, mime_type="image/jpeg"),
                prompt,
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.2,
            ),
        )
        return json.loads(resp.text)
    except Exception:
        return None


def _load_index() -> Dict[str, Any]:
    if INDEX_FILE.exists():
        try:
            return json.loads(INDEX_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_index(index_data: Dict[str, Any]) -> None:
    INDEX_FILE.parent.mkdir(parents=True, exist_ok=True)
    INDEX_FILE.write_text(json.dumps(index_data, ensure_ascii=False, indent=2), encoding="utf-8")


def analyze_video(
    video_path: str,
    use_gemini: bool = True,
    api_key: str = "",
    model_name: str = "gemini-2.5-flash",
    force: bool = False,
) -> Dict[str, Any]:
    p = Path(video_path)
    if not p.exists():
        return {"ok": False, "video_path": video_path, "error": f"File không tồn tại: {video_path}"}

    h = _clip_hash(video_path)
    index = _load_index()
    cached = index.get(h)
    if cached and not force:
        if not (use_gemini and api_key and not cached.get("vision_enriched")):
            return cached

    scenes_raw = _detect_scenes(str(p))
    scenes, thumbs = _extract_shot_metrics_and_frames(str(p), scenes_raw)
    sb_path = CACHE_DIR / f"{p.stem}_{h}_storyboard.jpg"
    storyboard = _save_storyboard(thumbs, sb_path)

    vision_enriched = False
    summary = f"Clip không lời '{p.name}' gồm {len(scenes)} phân đoạn (đã tạo bảng storyboard tại {storyboard})."

    if use_gemini and api_key:
        gem = _describe_with_gemini(storyboard, p.name, scenes, api_key, model_name)
        if gem:
            vision_enriched = True
            summary = gem.get("summary") or summary
            by_idx = {int(s.get("scene_index", -1)): s for s in gem.get("scenes", []) if isinstance(s, dict)}
            for sc in scenes:
                g = by_idx.get(sc["scene_index"])
                if g:
                    sc["title"] = g.get("title") or sc["title"]
                    sc["description"] = g.get("description") or sc["description"]
                    sc["suggested_sfx"] = g.get("suggested_sfx") or ""

    result = {
        "ok": True,
        "hash": h,
        "filename": p.name,
        "video_path": str(p),
        "storyboard_path": storyboard,
        "vision_enriched": vision_enriched,
        "summary": summary,
        "scene_count": len(scenes),
        "scenes": scenes,
    }
    index[h] = result
    _save_index(index)
    return result


def analyze_videos(
    video_paths: List[str],
    use_gemini: bool = True,
    api_key: str = "",
    model_name: str = "gemini-2.5-flash",
    force: bool = False,
) -> List[Dict[str, Any]]:
    return [
        analyze_video(vp, use_gemini=use_gemini, api_key=api_key, model_name=model_name, force=force)
        for vp in video_paths
    ]


def get_cached_index() -> List[Dict[str, Any]]:
    return list(_load_index().values())
