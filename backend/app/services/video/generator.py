from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Any, Optional

import imageio.v2 as imageio
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def _hex_to_rgb(hex_color: str, fallback: tuple[int, int, int] = (37, 99, 235)) -> tuple[int, int, int]:
    clean = (hex_color or "").lstrip("#")
    if len(clean) == 6:
        try:
            return tuple(int(clean[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
        except ValueError:
            pass
    return fallback


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = ["arialbd.ttf", "calibrib.ttf"] if bold else ["arial.ttf", "calibri.ttf"]
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _draw_wrapped(
    draw: ImageDraw.ImageDraw,
    text: str,
    x: int,
    y: int,
    max_chars: int,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: tuple[int, int, int],
    line_gap: int = 10,
    max_lines: int = 5,
) -> int:
    lines = textwrap.wrap((text or "").strip(), width=max_chars)[:max_lines]
    curr_y = y
    for line in lines:
        draw.text((x, curr_y), line, fill=fill, font=font)
        bbox = draw.textbbox((x, curr_y), line, font=font)
        curr_y += (bbox[3] - bbox[1]) + line_gap
    return curr_y


def _blend_rgb(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))  # type: ignore[return-value]


def _make_gradient_bg(w: int, h: int, top_rgb: tuple[int, int, int], bot_rgb: tuple[int, int, int]) -> Image.Image:
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    for c in range(3):
        col = np.linspace(top_rgb[c], bot_rgb[c], h, dtype=np.uint8)[:, None]
        arr[:, :, c] = col
    return Image.fromarray(arr, mode="RGB")


def _paste_contain(canvas: Image.Image, img_path: Optional[Path], box: tuple[int, int, int, int], card_bg: Optional[tuple[int, int, int]] = None) -> None:
    if not img_path or not img_path.exists():
        return
    bx, by, bw, bh = box
    if card_bg is not None:
        draw = ImageDraw.Draw(canvas)
        draw.rounded_rectangle([bx - 12, by - 12, bx + bw + 12, by + bh + 12], radius=24, fill=card_bg, outline=(203, 213, 225), width=2)
    try:
        with Image.open(img_path) as src:
            if src.mode not in ("RGB", "RGBA"):
                src = src.convert("RGBA")
            src.thumbnail((bw, bh), Image.Resampling.LANCZOS)
            px = bx + (bw - src.width) // 2
            py = by + (bh - src.height) // 2
            if src.mode == "RGBA":
                canvas.paste(src, (px, py), src)
            else:
                canvas.paste(src, (px, py))
    except Exception:
        pass


def _render_slide_frame(
    slide_idx: int,
    ppt_data: dict[str, Any],
    *,
    project_name: str,
    website_url: str,
    blog_url: str,
    p_rgb: tuple[int, int, int],
    s_rgb: tuple[int, int, int],
    a_rgb: tuple[int, int, int],
    logo_path: Optional[Path],
    valid_imgs: list[Path],
) -> np.ndarray:
    W, H = 1920, 1080
    is_hero = slide_idx in (1, 5)

    if is_hero:
        bg_top = _blend_rgb(s_rgb, (10, 15, 30), 0.45)
        bg_bot = _blend_rgb(s_rgb, (30, 41, 59), 0.25)
        img = _make_gradient_bg(W, H, bg_top, bg_bot)
        title_color = (255, 255, 255)
        body_color = (203, 213, 225)
        muted_color = (148, 163, 184)
        pill_bg = _blend_rgb(p_rgb, (30, 41, 59), 0.5)
        pill_fg = (255, 255, 255)
    else:
        img = _make_gradient_bg(W, H, (248, 250, 252), (238, 244, 255))
        title_color = s_rgb
        body_color = (51, 65, 85)
        muted_color = (100, 116, 139)
        pill_bg = _blend_rgb(p_rgb, (255, 255, 255), 0.85)
        pill_fg = p_rgb

    draw = ImageDraw.Draw(img)

    # Subtle decorative accent circles in top-right
    accent_soft = _blend_rgb(p_rgb, bg_top if is_hero else (248, 250, 252), 0.85)
    draw.ellipse([W - 380, -180, W + 160, 360], fill=accent_soft)

    # Top accent bar
    draw.rectangle([0, 0, W, 10], fill=p_rgb)
    draw.rectangle([0, 0, 420, 10], fill=a_rgb)

    # Header: Logo or Brand Name + Slide Pill
    if logo_path and logo_path.exists():
        _paste_contain(img, logo_path, (80, 34, 320, 96))
    else:
        draw.rounded_rectangle([80, 44, 96, 98], radius=4, fill=a_rgb)
        draw.text((114, 50), project_name, fill=title_color, font=_load_font(34, bold=True))

    # Slide counter pill
    draw.rounded_rectangle([W - 250, 44, W - 80, 92], radius=24, fill=pill_bg, outline=p_rgb, width=2)
    draw.text((W - 222, 54), f"SLIDE 0{slide_idx} / 05", fill=pill_fg, font=_load_font(20, bold=True))

    # Header divider
    div_color = (51, 65, 85) if is_hero else (226, 232, 240)
    draw.line([(80, 136), (W - 80, 136)], fill=div_color, width=2)

    f_h1 = _load_font(64, bold=True)
    f_h2 = _load_font(48, bold=True)
    f_card_t = _load_font(30, bold=True)
    f_body = _load_font(26, bold=False)
    f_url = _load_font(22, bold=True)
    card_bg = (255, 255, 255)

    if slide_idx == 1:
        s1 = ppt_data.get("slide_1", {})
        has_img = len(valid_imgs) >= 1
        draw.rounded_rectangle([80, 185, 280, 225], radius=18, fill=a_rgb)
        draw.text((104, 193), "FEATURED GUIDE", fill=(255, 255, 255), font=_load_font(18, bold=True))
        y_after = _draw_wrapped(draw, str(s1.get("title", project_name)), 80, 255, 26 if has_img else 38, f_h1, title_color, 18, 4)
        _draw_wrapped(draw, str(s1.get("subtitle", "")), 80, max(y_after + 24, 520), 38 if has_img else 58, f_body, body_color, 14, 3)
        if has_img:
            _paste_contain(img, valid_imgs[0], (1120, 190, 700, 620), card_bg=(255, 255, 255))

    elif slide_idx == 2:
        s2 = ppt_data.get("slide_2", {})
        draw.text((80, 165), str(s2.get("heading", "Key Information")), fill=title_color, font=f_h2)
        sections = (s2.get("sections") or [])[:4]
        has_img = len(valid_imgs) >= 2
        card_w = 1020 if has_img else 1760
        for i, sec in enumerate(sections):
            top = 255 + i * 185
            draw.rounded_rectangle([80, top, 80 + card_w, top + 160], radius=18, fill=card_bg, outline=(226, 232, 240), width=2)
            draw.rounded_rectangle([80, top, 94, top + 160], radius=6, fill=a_rgb if i % 2 else p_rgb)
            draw.text((120, top + 20), str(sec.get("title", ""))[:54], fill=p_rgb, font=f_card_t)
            _draw_wrapped(draw, str(sec.get("description", "")), 120, top + 70, 56 if has_img else 96, f_body, body_color, 8, 2)
        if has_img:
            _paste_contain(img, valid_imgs[1], (1160, 255, 660, 680), card_bg=(255, 255, 255))

    elif slide_idx == 3:
        s3 = ppt_data.get("slide_3", {})
        draw.text((80, 165), str(s3.get("heading", "Step-by-Step Process")), fill=title_color, font=f_h2)
        steps = (s3.get("steps") or [])[:3]
        has_img = len(valid_imgs) >= 3
        total_w = 1120 if has_img else 1760
        step_w = (total_w - 80) // max(1, len(steps))
        for i, st in enumerate(steps):
            lx = 80 + i * (step_w + 40)
            accent = a_rgb if i % 2 else p_rgb
            draw.rounded_rectangle([lx, 265, lx + step_w, 880], radius=22, fill=card_bg, outline=(226, 232, 240), width=2)
            draw.rounded_rectangle([lx + 24, 295, lx + 150, 337], radius=16, fill=accent)
            draw.text((lx + 42, 304), f"STEP {st.get('step_number', i + 1)}", fill=(255, 255, 255), font=_load_font(20, bold=True))
            y_t = _draw_wrapped(draw, str(st.get("title", "")), lx + 24, 365, 18, f_card_t, s_rgb, 10, 3)
            _draw_wrapped(draw, str(st.get("description", "")), lx + 24, y_t + 20, 22, f_body, body_color, 10, 6)
        if has_img:
            _paste_contain(img, valid_imgs[2], (1260, 265, 560, 615), card_bg=(255, 255, 255))

    elif slide_idx == 4:
        s4 = ppt_data.get("slide_4", {})
        draw.text((80, 165), str(s4.get("heading", "Key Takeaways")), fill=title_color, font=f_h2)
        points = (s4.get("points") or [])[:4]
        for i, pt in enumerate(points):
            col = i % 2
            row = i // 2
            lx = 80 + col * 890
            ty = 265 + row * 295
            draw.rounded_rectangle([lx, ty, lx + 850, ty + 255], radius=20, fill=card_bg, outline=(226, 232, 240), width=2)
            draw.ellipse([lx + 28, ty + 28, lx + 82, ty + 82], fill=a_rgb if i % 2 else p_rgb)
            draw.text((lx + 47, ty + 39), str(i + 1), fill=(255, 255, 255), font=_load_font(26, bold=True))
            _draw_wrapped(draw, str(pt.get("title", "")), lx + 104, ty + 30, 36, f_card_t, s_rgb, 8, 2)
            _draw_wrapped(draw, str(pt.get("description", "")), lx + 104, ty + 118, 42, f_body, body_color, 8, 3)

    else:
        s5 = ppt_data.get("slide_5", {})
        draw.text((80, 195), str(s5.get("heading", "Conclusion & Next Steps")), fill=title_color, font=f_h1)
        _draw_wrapped(draw, str(s5.get("closing_message", "")), 80, 315, 65, f_body, body_color, 14, 4)
        draw.rounded_rectangle([80, 520, W - 80, 730], radius=24, fill=p_rgb, outline=a_rgb, width=3)
        _draw_wrapped(draw, str(s5.get("cta_text", "")), 130, 585, 58, _load_font(36, bold=True), (255, 255, 255), 14, 3)

    # Footer bar + progress bar
    draw.line([(80, H - 96), (W - 80, H - 96)], fill=div_color, width=2)
    draw.text((80, H - 70), f"{website_url}", fill=a_rgb if is_hero else p_rgb, font=f_url)
    blog_short = blog_url[:75] + ("..." if len(blog_url) > 75 else "")
    draw.text((W - 860, H - 70), f"Source: {blog_short}", fill=muted_color, font=_load_font(20, bold=False))

    prog_w = int(W * (slide_idx / 5.0))
    draw.rectangle([0, H - 10, W, H], fill=div_color)
    draw.rectangle([0, H - 10, prog_w, H], fill=a_rgb)

    img = img.resize((960, 540), Image.Resampling.LANCZOS)
    return np.array(img)


def generate_video_from_ppt_data(
    ppt_data: dict[str, Any],
    output_path: Path,
    *,
    project_name: str,
    website_url: str,
    blog_url: str,
    primary_color: str = "#2563EB",
    secondary_color: str = "#0F172A",
    accent_color: str = "#10B981",
    logo_path: Optional[Path] = None,
    image_paths: Optional[list[Path]] = None,
    seconds_per_slide: int = 3,
) -> Path:
    """Render the 5-slide PPT structure into a 1280x720 HD MP4 video."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    p_rgb = _hex_to_rgb(primary_color, (37, 99, 235))
    s_rgb = _hex_to_rgb(secondary_color, (15, 23, 42))
    a_rgb = _hex_to_rgb(accent_color, (16, 185, 129))
    valid_imgs = [p for p in (image_paths or []) if p.exists()]

    frames = [
        _render_slide_frame(
            idx,
            ppt_data,
            project_name=project_name,
            website_url=website_url,
            blog_url=blog_url,
            p_rgb=p_rgb,
            s_rgb=s_rgb,
            a_rgb=a_rgb,
            logo_path=logo_path,
            valid_imgs=valid_imgs,
        )
        for idx in range(1, 6)
    ]

    fps = 8
    hold_frames = max(1, seconds_per_slide) * fps
    fade_frames = 4  # 0.5s smooth crossfade

    with imageio.get_writer(
        str(output_path),
        fps=fps,
        codec="libx264",
        pixelformat="yuv420p",
        ffmpeg_params=["-preset", "ultrafast", "-threads", "1", "-tune", "zerolatency"],
    ) as writer:
        for idx, frame in enumerate(frames):
            for _ in range(hold_frames):
                writer.append_data(frame)
            if idx < len(frames) - 1:
                next_frame = frames[idx + 1]
                for f in range(1, fade_frames + 1):
                    alpha = f / (fade_frames + 1)
                    blended = ((1.0 - alpha) * frame + alpha * next_frame).astype(np.uint8)
                    writer.append_data(blended)

    if not output_path.exists() or output_path.stat().st_size == 0:
        raise RuntimeError("Generated MP4 video file is missing or empty.")
    return output_path


def _is_youtube_channel_url(url: str) -> bool:
    low = (url or "").strip().lower()
    if "youtube.com" not in low:
        return False
    if "watch?v=" in low or "/shorts/" in low or "youtu.be/" in low:
        return False
    return any(seg in low for seg in ("/@", "/channel/", "/c/", "/user/"))


def _pick_best_channel_entry(entries: list[dict[str, Any]], topic_query: str) -> Optional[dict[str, Any]]:
    tokens = [t.lower() for t in (topic_query or "").split() if len(t) >= 3]
    best_entry: Optional[dict[str, Any]] = None
    best_score = -1
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        haystack = f"{entry.get('title', '')} {entry.get('description', '')}".lower()
        score = sum(1 for tok in tokens if tok in haystack)
        if score > best_score:
            best_score = score
            best_entry = entry
    return best_entry or (entries[0] if entries else None)


def download_related_youtube_video(
    topic_query: str,
    output_dir: Path,
    file_stem: str,
    youtube_url: str = "",
) -> dict[str, str]:
    """Download a direct YouTube video, pick the best topic match from a YouTube channel, or search YouTube."""
    import yt_dlp

    output_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg_path = imageio_ffmpeg.get_ffmpeg_exe()
    out_template = str(output_dir / f"{file_stem}_YouTube.%(ext)s")
    clean_url = (youtube_url or "").strip()

    ydl_opts: dict[str, Any] = {
        "format": "best[ext=mp4][height<=720]/bestvideo[height<=720]+bestaudio/best",
        "outtmpl": out_template,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "ffmpeg_location": ffmpeg_path,
        "merge_output_format": "mp4",
    }
    if not clean_url or _is_youtube_channel_url(clean_url):
        ydl_opts["match_filter"] = yt_dlp.utils.match_filter_func("duration <= 900")

    target_query = f"ytsearch3:{topic_query}"
    if clean_url:
        if _is_youtube_channel_url(clean_url):
            ch_url = clean_url.rstrip("/")
            if not any(ch_url.lower().endswith(s) for s in ("/videos", "/shorts", "/streams")):
                ch_url = f"{ch_url}/videos"
            with yt_dlp.YoutubeDL({"extract_flat": True, "playlistend": 25, "quiet": True, "no_warnings": True}) as flat_ydl:
                ch_info = flat_ydl.extract_info(ch_url, download=False)
            ch_entries = (ch_info.get("entries") or []) if isinstance(ch_info, dict) else []
            best = _pick_best_channel_entry(ch_entries, topic_query)
            if not best:
                raise RuntimeError("No videos found on the provided YouTube channel.")
            vid_id = best.get("id") or ""
            target_query = best.get("webpage_url") or best.get("url") or (f"https://www.youtube.com/watch?v={vid_id}" if vid_id else "")
            if not target_query:
                raise RuntimeError("Could not resolve a downloadable video URL from the channel.")
        else:
            target_query = clean_url

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(target_query, download=True)
        entries = info.get("entries") if isinstance(info, dict) else None
        chosen = entries[0] if entries else info
        if not chosen:
            raise RuntimeError("No matching YouTube video found.")

        video_url = chosen.get("webpage_url") or clean_url or ""
        video_title = chosen.get("title") or topic_query
        downloaded = Path(ydl.prepare_filename(chosen)).with_suffix(".mp4")
        if not downloaded.exists():
            mp4s = list(output_dir.glob(f"{file_stem}_YouTube*.mp4"))
            if mp4s:
                downloaded = mp4s[0]
            else:
                raise RuntimeError("YouTube download completed without an MP4 file.")

        (output_dir / "youtube_source.txt").write_text(
            f"Title: {video_title}\nYouTube URL: {video_url}\n",
            encoding="utf-8",
        )
        return {"file_path": str(downloaded), "title": str(video_title), "url": str(video_url)}
