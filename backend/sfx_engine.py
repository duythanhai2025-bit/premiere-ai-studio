import json
import re
import subprocess
import time
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
MMAUDIO_DIR = ROOT_DIR / "tools" / "MMAudio"
MMAUDIO_VENV_PY = MMAUDIO_DIR / ".venv" / "Scripts" / "python.exe"
SFX_OUT_DIR = ROOT_DIR / "workspace_cache" / "sfx"
SFX_TEMP_DIR = ROOT_DIR / "workspace_cache" / "sfx_tmp"
SFX_OUT_DIR.mkdir(parents=True, exist_ok=True)
SFX_TEMP_DIR.mkdir(parents=True, exist_ok=True)


def mmaudio_status() -> Dict[str, Any]:
    repo_ok = (MMAUDIO_DIR / "demo.py").exists()
    venv_ok = MMAUDIO_VENV_PY.exists()
    ready = False
    cuda_ok = False
    if repo_ok and venv_ok:
        try:
            chk = subprocess.run(
                [str(MMAUDIO_VENV_PY), "-c", "import torch, mmaudio; print(torch.cuda.is_available())"],
                capture_output=True,
                text=True,
                timeout=15,
                cwd=str(MMAUDIO_DIR),
            )
            if chk.returncode == 0:
                ready = True
                cuda_ok = "True" in chk.stdout
        except Exception:
            ready = False
    return {
        "repo_cloned": repo_ok,
        "venv_exists": venv_ok,
        "ready": ready,
        "cuda_available": cuda_ok,
        "mmaudio_dir": str(MMAUDIO_DIR),
    }


def _cut_video_segment(video_path: str, in_sec: float, out_sec: float, out_mp4: Path) -> float:
    dur = max(1.0, min(30.0, (out_sec - in_sec) if out_sec > in_sec else 8.0))
    cmd = [
        "ffmpeg",
        "-y",
        "-ss",
        f"{max(0.0, in_sec):.3f}",
        "-i",
        video_path,
        "-t",
        f"{dur:.3f}",
        "-an",
        "-vf",
        "scale='min(720,iw)':-2",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-pix_fmt",
        "yuv420p",
        str(out_mp4),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg cắt đoạn video thất bại: {proc.stderr[-400:]}")
    return dur


def _convert_to_premiere_wav(src_audio: Path, dst_wav: Path) -> Path:
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(src_audio),
        "-ar",
        "48000",
        "-ac",
        "2",
        "-c:a",
        "pcm_s16le",
        str(dst_wav),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg chuyển đổi WAV thất bại: {proc.stderr[-300:]}")
    return dst_wav


_CATALOG_CACHE: Dict[str, Any] = {"path": "", "mtime": 0.0, "items": []}


def _strip_accents(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower()


def search_sfx_library(
    sfx_library_dir: str,
    query: str,
    limit: int = 12,
    role: str = "",
    exclude_compilations: bool = True,
) -> List[Dict[str, Any]]:
    if not sfx_library_dir:
        return []
    base = Path(sfx_library_dir)
    if not base.exists():
        return []

    q_norm = _strip_accents(query or "")
    tokens = [t for t in re.split(r"[\s,._\-/]+", q_norm) if len(t) >= 2]
    role_norm = (role or "").strip().lower()

    # Fast path: use curated audio_catalog.json if present (indexes all 10,000+ project sounds)
    cat_file = base / "audio_catalog.json"
    if cat_file.exists():
        mtime = cat_file.stat().st_mtime
        if _CATALOG_CACHE["path"] != str(cat_file) or _CATALOG_CACHE["mtime"] != mtime:
            data = json.loads(cat_file.read_text(encoding="utf-8"))
            _CATALOG_CACHE["path"] = str(cat_file)
            _CATALOG_CACHE["mtime"] = mtime
            _CATALOG_CACHE["items"] = data.get("items") or []

        scored = []
        token_res = [re.compile(r"(?<![a-z0-9])" + re.escape(t) + r"(?![a-z0-9])") for t in tokens]
        for it in _CATALOG_CACHE["items"]:
            if exclude_compilations and "compilation" in (it.get("tags") or []):
                continue
            if role_norm and role_norm not in str(it.get("role") or "").lower():
                continue
            hay = it.get("search_key") or ""
            it_tags = set(it.get("tags") or [])
            if tokens:
                score = 0.0
                for t, rx in zip(tokens, token_res):
                    if t in it_tags:
                        score += 2.5
                    elif rx.search(hay):
                        score += 1.5
            else:
                score = 1.0
            if score > 0:
                if it.get("curated_sub"):
                    score += 0.5
                scored.append((score, it))
        scored.sort(key=lambda x: (-x[0], x[1].get("name", "")))
        return [
            {
                "filename": it["name"],
                "path": it["path"],
                "role": it.get("role", ""),
                "curated_sub": it.get("curated_sub", ""),
                "size_kb": it.get("size_kb", 0),
                "tags": it.get("tags", []),
                "score": round(sc, 1),
            }
            for sc, it in scored[:limit]
        ]

    # Fallback path: scan folder directly
    exts = {".wav", ".mp3", ".flac", ".aif", ".aiff", ".ogg", ".m4a", ".aac"}
    scored_fb = []
    for p in base.rglob("*"):
        if p.is_file() and p.suffix.lower() in exts:
            hay = _strip_accents(str(p.relative_to(base)))
            score = sum(1 for t in tokens if t in hay) if tokens else 1
            if score > 0:
                scored_fb.append((score, p))
    scored_fb.sort(key=lambda x: (-x[0], x[1].name))
    return [{"filename": p.name, "path": str(p), "score": sc} for sc, p in scored_fb[:limit]]


def generate_sfx_mmaudio(
    video_path: str = "",
    in_sec: float = 0.0,
    out_sec: float = 8.0,
    prompt: str = "",
    negative_prompt: str = "music, speech, voice, distortion, static noise",
    variant: str = "large_44k_v2",
) -> Dict[str, Any]:
    st = mmaudio_status()
    if not st["ready"]:
        raise RuntimeError(
            "MMAudio GPU chưa hoàn tất cài đặt môi trường (.venv). "
            f"Hãy chạy file {ROOT_DIR / 'install_mmaudio.ps1'} (1 chạm) rồi thử lại."
        )

    ts = int(time.time())
    safe_tag = re.sub(r"[^a-zA-Z0-9]+", "_", (prompt or Path(video_path).stem or "sfx"))[:36].strip("_") or "sfx"
    run_dir = SFX_TEMP_DIR / f"run_{ts}_{safe_tag}"
    run_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        str(MMAUDIO_VENV_PY),
        str(MMAUDIO_DIR / "demo.py"),
        "--variant",
        variant,
        "--output",
        str(run_dir),
        "--skip_video_composite",
        "--prompt",
        prompt or "",
        "--negative_prompt",
        negative_prompt,
    ]

    dur = max(1.0, min(30.0, (out_sec - in_sec) if out_sec > in_sec else 8.0))
    if video_path and Path(video_path).exists():
        seg_mp4 = run_dir / "segment.mp4"
        dur = _cut_video_segment(video_path, in_sec, out_sec, seg_mp4)
        cmd.extend(["--video", str(seg_mp4), "--duration", f"{dur:.2f}"])
    else:
        cmd.extend(["--duration", f"{dur:.2f}"])

    proc = subprocess.run(cmd, cwd=str(MMAUDIO_DIR), capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"MMAudio lỗi khi sinh âm thanh:\n{(proc.stderr or proc.stdout)[-800:]}")

    audio_candidates = list(run_dir.glob("*.flac")) + list(run_dir.glob("*.wav"))
    if not audio_candidates:
        raise RuntimeError("MMAudio chạy xong nhưng không tìm thấy file âm thanh đầu ra.")

    raw_audio = max(audio_candidates, key=lambda x: x.stat().st_mtime)
    final_wav = SFX_OUT_DIR / f"sfx_{safe_tag}_{ts}.wav"
    _convert_to_premiere_wav(raw_audio, final_wav)

    return {
        "ok": True,
        "engine": "mmaudio",
        "filename": final_wav.name,
        "audio_path": str(final_wav),
        "duration": round(dur, 2),
        "prompt": prompt,
    }


def generate_or_find_sfx(
    video_path: str = "",
    in_sec: float = 0.0,
    out_sec: float = 8.0,
    prompt: str = "",
    engine: str = "mmaudio",
    sfx_library_dir: str = "",
    variant: str = "large_44k_v2",
) -> Dict[str, Any]:
    if engine == "library":
        matches = search_sfx_library(sfx_library_dir, prompt or Path(video_path).stem)
        if not matches:
            raise RuntimeError(
                "Không tìm thấy file SFX khớp từ khóa trong thư mục Kho SFX cá nhân. "
                "Hãy cấu hình Thư mục Kho SFX ở tab Cài đặt hoặc chuyển sang chế độ MMAudio Local GPU."
            )
        top = matches[0]
        return {
            "ok": True,
            "engine": "library",
            "filename": top["filename"],
            "audio_path": top["path"],
            "matches": matches,
        }

    return generate_sfx_mmaudio(
        video_path=video_path,
        in_sec=in_sec,
        out_sec=out_sec,
        prompt=prompt,
        variant=variant,
    )
