"""
snapshot_extractor.py  -  snapshots for the lecture notes (merged from Folder 2)

main.py calls:
    sections = extract_snapshots_for_sections(video_id=..., video_url=..., sections=...,
                   transcript=<caption segments>, base_cache_dir=<backend folder>, max_figs=15)

What happens:
  1. The video (video stream only, <=720p) is downloaded with yt-dlp.
  2. Folder 2's detector finds the COMPLETED slide / diagram of every content episode
     (~1 frame per second, Canny edges, "settled" frames, edge retention).
  3. Full-resolution frames are saved to  <backend>/snapshot_cache/<video_id>/fig_NN.jpg
     (main.py already serves that folder at  /snapshots ).
  4. Every snapshot is attached to the note section whose time window contains it:
        section["snapshots"]  = [{figure_number, url, timestamp, time_label, caption}, ...]
        section["start_sec"], section["end_sec"], section["time_label"]
  Results are cached (snapshots.json), so analysing the same video again is instant.

Optional: prefetch(video_id, url) starts steps 1-3 in a background thread so they run
while the transcript and notes are being generated; extract_snapshots_for_sections()
then simply waits for that job.
"""
import json
import os
import re
import shutil
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import cv2
    import numpy as np
except ImportError:          # the server must still start; snapshots then report this clearly
    cv2 = None               # type: ignore[assignment]
    np = None                # type: ignore[assignment]

SNAP_MAX_HEIGHT = int(os.environ.get("SNAP_MAX_HEIGHT", "720"))
KEEP_VIDEO = os.environ.get("SNAP_KEEP_VIDEO", "0") == "1"
CACHE_VERSION = 1
DEFAULT_ROOT = Path(__file__).resolve().parent      # the backend folder
_JOBS: Dict[str, "_Job"] = {}
_LOCK = threading.Lock()


def mmss(t: float) -> str:
    t = int(max(0, t))
    return f"{t // 60:02d}:{t % 60:02d}"


def _log(msg: str) -> None:
    print(f"[Snapshots] {msg}", flush=True)


# --------------------------------------------------------------------------- #
# 1. Download (video stream only - no audio, so no ffmpeg merge is needed)
# --------------------------------------------------------------------------- #
def _download_video(url_or_id: str, dest: Path) -> Path:
    import yt_dlp
    url = url_or_id if "://" in url_or_id else f"https://www.youtube.com/watch?v={url_or_id}"
    h = SNAP_MAX_HEIGHT
    opts = {
        "format": f"bv*[height<={h}][vcodec^=avc1]/bv*[height<={h}]/b[height<={h}]/best",
        "outtmpl": str(dest.with_suffix("")) + ".%(ext)s",
        "quiet": True, "no_warnings": True, "noplaylist": True,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([url])
    for f in sorted(dest.parent.glob(dest.stem + ".*")):
        if f.suffix not in (".part", ".json", ".ytdl"):
            return f
    raise FileNotFoundError("yt-dlp finished but no video file was found")


# --------------------------------------------------------------------------- #
# 2. Snapshot detection  (unchanged algorithm from Folder 2 lecture_report.py)
#    ~1 frame/sec, find moments where content has "settled", keep the LAST settled
#    frame of each content episode (= the completed diagram, not the half-drawn one).
# --------------------------------------------------------------------------- #
def sample_frames(video, step_s=1.0, width=480):
    """Read video at ~1 fps, return list of (timestamp, grayscale_frame)."""
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    step = max(1, int(round(fps * step_s)))
    out = []
    i = 0
    while cap.grab():
        if i % step == 0:
            ok, frame = cap.retrieve()
            if not ok:
                break
            h, w = frame.shape[:2]
            small = cv2.resize(frame, (width, int(h * width / w)))
            gray = cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), (3, 3), 0)
            out.append((i / fps, gray))
        i += 1
    cap.release()
    return out


def retention(old_edges, new_edges_dilated):
    """Fraction of the old frame's strokes still visible in the new frame."""
    n = old_edges.sum()
    if n == 0:
        return 1.0
    return float((old_edges & new_edges_dilated).sum() / n)


def find_snapshots(samples, settle_n=3, motion_thr=0.02, same_ep_ret=0.6,
                   min_edge_density=0.004, min_dwell_s=4, dup_ret=0.9):
    k = np.ones((5, 5), np.uint8)
    edges = [cv2.Canny(g, 80, 160) > 0 for _, g in samples]
    dil = [cv2.dilate(e.astype(np.uint8), k) > 0 for e in edges]
    motion = [0.0] + [
        float((cv2.absdiff(samples[i][1], samples[i - 1][1]) > 25).mean())
        for i in range(1, len(samples))
    ]
    settled = [
        i for i in range(settle_n, len(samples))
        if all(m < motion_thr for m in motion[i - settle_n + 1: i + 1])
    ]

    episodes = []
    cur = None
    start = None
    for c in settled:
        if cur is None:
            cur = c
            start = c
        elif retention(edges[cur], dil[c]) >= same_ep_ret:
            cur = c
        else:
            episodes.append((start, cur))
            cur = c
            start = c
    if cur is not None:
        episodes.append((start, cur))

    cands = []
    for s, e in episodes:
        dens = float(edges[e].mean())
        dwell = samples[e][0] - samples[s][0]
        if dens < min_edge_density or dwell < min_dwell_s:
            continue
        is_dup = any(
            retention(edges[e], dil[a["idx"]]) > dup_ret
            and retention(edges[a["idx"]], dil[e]) > dup_ret
            for a in cands
        )
        if is_dup:
            continue
        cands.append({"idx": e, "t": samples[e][0], "start_t": samples[s][0],
                      "score": dens * min(dwell, 20)})
    return cands


def grab_full_frames(video, snaps):
    """Seek the original video and retrieve full-resolution frames."""
    cap = cv2.VideoCapture(str(video))
    for s in snaps:
        cap.set(cv2.CAP_PROP_POS_MSEC, s["t"] * 1000)
        ok, frame = cap.read()
        s["img"] = frame if ok else None
    cap.release()
    return [s for s in snaps if s["img"] is not None]


def _video_duration(video) -> float:
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    frames = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0
    cap.release()
    return float(frames / fps) if frames else 0.0


def _analyze_video(video: Path, out_dir: Path, max_figs: int) -> Dict[str, Any]:
    t = time.time()
    samples = sample_frames(video)
    cands = find_snapshots(samples)
    _log(f"detection: {len(samples)} frames sampled -> {len(cands)} candidates "
         f"({time.time() - t:.1f}s)")
    if len(cands) > max_figs:
        cands = sorted(sorted(cands, key=lambda s: -s["score"])[:max_figs], key=lambda s: s["t"])
    cands = grab_full_frames(video, cands)

    figs = []
    for n, s in enumerate(cands, 1):
        fname = f"fig_{n:02d}.jpg"
        cv2.imwrite(str(out_dir / fname), s["img"], [cv2.IMWRITE_JPEG_QUALITY, 90])
        figs.append({"n": n, "t": round(s["t"], 2), "start_t": round(s["start_t"], 2),
                     "score": round(s["score"], 4), "file": fname})
    duration = _video_duration(video) or (samples[-1][0] if samples else 0.0)
    return {"version": CACHE_VERSION, "duration": round(duration, 2), "figures": figs}


# --------------------------------------------------------------------------- #
# 3. Produce (download + detect) with a cache, optionally in a background thread
# --------------------------------------------------------------------------- #
def _cache_dir(root: Path, video_id: str) -> Path:
    return Path(root) / "snapshot_cache" / video_id


def _load_cache(out_dir: Path) -> Optional[Dict[str, Any]]:
    f = out_dir / "snapshots.json"
    if not f.exists():
        return None
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
        if data.get("version") == CACHE_VERSION and all((out_dir / x["file"]).exists() for x in data["figures"]):
            return data
    except Exception:
        pass
    return None


def _produce(video_id: str, url: str, root: Path, max_figs: int) -> Dict[str, Any]:
    if cv2 is None or np is None:
        raise RuntimeError("opencv-python / numpy are not installed: run  pip install opencv-python numpy")
    out_dir = _cache_dir(root, video_id)
    cached = _load_cache(out_dir)
    if cached:
        _log(f"using cached snapshots for {video_id} ({len(cached['figures'])} figures)")
        return cached
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    _log(f"downloading video for {video_id} (<= {SNAP_MAX_HEIGHT}p, video stream only)...")
    video = _download_video(url or video_id, out_dir / "video_tmp.mp4")
    _log(f"download done ({time.time() - t0:.1f}s)")
    try:
        data = _analyze_video(video, out_dir, max_figs)
    finally:
        if not KEEP_VIDEO:
            try:
                video.unlink()
            except OSError:
                pass
    (out_dir / "snapshots.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    _log(f"{len(data['figures'])} snapshots saved to {out_dir} (total {time.time() - t0:.1f}s)")
    return data


class _Job:
    def __init__(self, video_id: str, url: str, root: Path, max_figs: int):
        self.video_id, self.url, self.root, self.max_figs = video_id, url, Path(root), max_figs
        self.result: Optional[Dict[str, Any]] = None
        self.error: Optional[BaseException] = None
        self.thread = threading.Thread(target=self._run, daemon=True, name=f"snap-{video_id}")
        self.thread.start()

    def _run(self):
        try:
            self.result = _produce(self.video_id, self.url, self.root, self.max_figs)
        except BaseException as e:  # noqa: BLE001
            self.error = e
            _log(f"background job failed: {type(e).__name__}: {str(e)[:200]}")


def prefetch(video_id: str, url: str, root: Optional[Path] = None, max_figs: int = 15) -> None:
    """Start download + detection in the background (safe to call more than once)."""
    root = Path(root) if root else DEFAULT_ROOT
    with _LOCK:
        job = _JOBS.get(video_id)
        if job and job.error is None:
            return
        _JOBS[video_id] = _Job(video_id, url, root, max_figs)


def _get_result(video_id: str, url: str, root: Path, max_figs: int) -> Dict[str, Any]:
    with _LOCK:
        job = _JOBS.get(video_id)
    if job is not None:
        job.thread.join()
        if job.error is not None:
            with _LOCK:
                _JOBS.pop(video_id, None)
            raise job.error
        data, job_root = job.result, job.root
        if job_root.resolve() != Path(root).resolve():      # job wrote somewhere else -> copy
            src, dst = _cache_dir(job_root, video_id), _cache_dir(root, video_id)
            if src.exists() and not dst.exists():
                shutil.copytree(src, dst)
        return data  # type: ignore[return-value]
    return _produce(video_id, url, Path(root), max_figs)


# --------------------------------------------------------------------------- #
# 4. Align snapshots with the note sections
# --------------------------------------------------------------------------- #
def _segments(transcript) -> List[Dict[str, Any]]:
    """Caption segments -> [{start, end, text, words}] (empty if transcript is plain text)."""
    out: List[Dict[str, Any]] = []
    if isinstance(transcript, list):
        for s in transcript:
            if not isinstance(s, dict):
                continue
            text = str(s.get("text", ""))
            text = re.sub(r"(?<=[A-Za-z])\ufffd(?=[A-Za-z])", "'", text).replace("\ufffd", " ")  # broken caption characters
            text = " ".join(text.split())
            words = len(text.split())
            if not words:
                continue
            try:
                start = float(s.get("start", 0.0))
                end = float(s["end"]) if "end" in s else start + float(s.get("duration", 0.0))
            except (TypeError, ValueError):
                continue
            out.append({"start": start, "end": max(end, start), "text": text, "words": words})
    out.sort(key=lambda s: s["start"])
    return out


def _time_at_ratio(ratio: float, segs: List[Dict[str, Any]]) -> float:
    """Time (s) at which `ratio` of all spoken words has been said."""
    total = sum(s["words"] for s in segs)
    target = max(0.0, min(1.0, ratio)) * total
    done = 0
    for s in segs:
        if target <= done + s["words"]:
            frac = (target - done) / s["words"]
            return s["start"] + frac * (s["end"] - s["start"])
        done += s["words"]
    return segs[-1]["end"]


def _section_bounds(sections: List[Dict[str, Any]], segs: List[Dict[str, Any]], duration: float) -> List[float]:
    """End time of every section (the last one is open-ended)."""
    n = len(sections)
    bounds = []
    for i, sec in enumerate(sections):
        r = sec.get("chunk_end_ratio")
        r = (i + 1) / n if r is None else float(r)
        bounds.append(_time_at_ratio(r, segs) if segs else r * duration)
    bounds[-1] = float("inf")
    return bounds


def _spoken(segs: List[Dict[str, Any]], a: float, b: float) -> str:
    return " ".join(s["text"] for s in segs if s["end"] >= a and s["start"] <= b).strip()


def _shorten(text: str, limit: int = 170) -> str:
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"


def extract_snapshots_for_sections(video_id: str, video_url: str, sections: List[Dict[str, Any]],
                                   transcript: Any = None, base_cache_dir: Any = None,
                                   max_figs: int = 15, **_ignored) -> List[Dict[str, Any]]:
    if not sections:
        return sections
    root = Path(base_cache_dir) if base_cache_dir else DEFAULT_ROOT
    data = _get_result(video_id, video_url, root, max_figs)
    figs = list(data["figures"])
    if len(figs) > max_figs:                               # asked for fewer than cached
        figs = sorted(sorted(figs, key=lambda f: -f.get("score", 0))[:max_figs], key=lambda f: f["t"])
    duration = float(data.get("duration") or 0.0)
    segs = _segments(transcript)
    if not duration and segs:
        duration = segs[-1]["end"]

    bounds = _section_bounds(sections, segs, duration)
    starts = [0.0] + bounds[:-1]
    for i, sec in enumerate(sections):
        end = bounds[i] if bounds[i] != float("inf") else (duration or starts[i])
        sec["start_sec"], sec["end_sec"] = round(starts[i], 1), round(end, 1)
        sec["time_label"] = f"{mmss(starts[i])}-{mmss(end)}"
        sec["snapshots"] = []

    for n, f in enumerate(sorted(figs, key=lambda f: f["t"]), 1):
        idx = next((i for i, b in enumerate(bounds) if f["t"] < b), len(sections) - 1)
        caption = _shorten(_spoken(segs, f["start_t"] - 2, f["t"] + 3)) if segs else ""
        sections[idx]["snapshots"].append({
            "figure_number": n,
            "url": f"/snapshots/{video_id}/{f['file']}",
            "timestamp": round(f["t"], 1),
            "time_label": mmss(f["t"]),
            "caption": caption,
        })
    _log("figures per section: " + ", ".join(f"{len(s['snapshots'])}" for s in sections))
    return sections