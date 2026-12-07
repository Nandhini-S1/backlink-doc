from __future__ import annotations

from io import BytesIO
from pathlib import Path
from typing import Any, Optional

from PIL import Image, ImageDraw, ImageFont

from backend.app.services.ai.provider import AIProvider


def _hex_to_rgb(hex_color: str, fallback: tuple[int, int, int] = (37, 99, 235)) -> tuple[int, int, int]:
    clean = (hex_color or "").lstrip("#")
    if len(clean) == 6:
        try:
            return tuple(int(clean[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
        except ValueError:
            pass
    return fallback


def brand_image_with_logo_and_link(
    pil_img: Image.Image,
    *,
    logo_path: Optional[Path] = None,
    website_url: str = "",
    primary_color: str = "#2563EB",
) -> Image.Image:
    """Overlay the project logo at the top-left and website URL at the bottom-left of the image."""
    has_logo = bool(logo_path and logo_path.exists())
    clean_url = (website_url or "").strip()
    if not has_logo and not clean_url:
        return pil_img

    canvas = pil_img.convert("RGBA")
    w, h = canvas.size
    pad = max(14, int(min(w, h) * 0.03))
    p_rgb = _hex_to_rgb(primary_color, (37, 99, 235))

    if has_logo and logo_path is not None:
        try:
            with Image.open(logo_path) as logo:
                if logo.mode not in ("RGB", "RGBA"):
                    logo = logo.convert("RGBA")
                max_lw = max(80, int(w * 0.24))
                max_lh = max(32, int(h * 0.11))
                logo.thumbnail((max_lw, max_lh), Image.Resampling.LANCZOS)
                inner = 10
                pill_w = logo.width + inner * 2
                pill_h = logo.height + inner * 2
                overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
                odraw = ImageDraw.Draw(overlay)
                odraw.rounded_rectangle(
                    [pad, pad, pad + pill_w, pad + pill_h],
                    radius=12,
                    fill=(255, 255, 255, 230),
                    outline=(*p_rgb, 180),
                    width=2,
                )
                canvas = Image.alpha_composite(canvas, overlay)
                if logo.mode == "RGBA":
                    canvas.paste(logo, (pad + inner, pad + inner), logo)
                else:
                    canvas.paste(logo, (pad + inner, pad + inner))
        except Exception:
            pass

    if clean_url:
        font_size = max(14, min(24, int(h * 0.026)))
        font: ImageFont.FreeTypeFont | ImageFont.ImageFont
        try:
            font = ImageFont.truetype("arialbd.ttf", font_size)
        except OSError:
            font = ImageFont.load_default()
        tmp_draw = ImageDraw.Draw(canvas)
        bbox = tmp_draw.textbbox((0, 0), clean_url, font=font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        inner_x, inner_y = 14, 8
        pill_w = tw + inner_x * 2
        pill_h = th + inner_y * 2
        by = max(pad, h - pad - pill_h)

        overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        odraw = ImageDraw.Draw(overlay)
        odraw.rounded_rectangle(
            [pad, by, pad + pill_w, by + pill_h],
            radius=10,
            fill=(255, 255, 255, 232),
            outline=(*p_rgb, 200),
            width=2,
        )
        canvas = Image.alpha_composite(canvas, overlay)
        draw = ImageDraw.Draw(canvas)
        draw.text((pad + inner_x, by + inner_y - 1), clean_url, fill=(*p_rgb, 255), font=font)

    return canvas.convert("RGB")


def generate_image_prompts(
    ai_provider: AIProvider,
    rendered_image_prompt: str,
    image_count: int = 3,
    fallback_topic: str = "Editorial visual",
) -> list[dict[str, str]]:
    """Ask the text model to craft distinct, text-free visual prompts based on the approved article."""
    system_prompt = (
        "You are an art director designing clean editorial photography and illustration prompts. "
        "Never include text, typography, watermarks, logos, or screenshots in any prompt. Return strict JSON."
    )
    data = ai_provider.generate_json(
        system_prompt=system_prompt,
        user_prompt=rendered_image_prompt,
        temperature=0.7,
    )
    raw_list = data.get("image_prompts", [])
    prompts: list[dict[str, str]] = []
    if isinstance(raw_list, list):
        for idx, item in enumerate(raw_list[:image_count], start=1):
            if isinstance(item, dict) and item.get("prompt"):
                prompts.append(
                    {
                        "index": str(idx),
                        "alt_text": str(item.get("alt_text") or f"{fallback_topic} visual {idx}").strip(),
                        "prompt": (
                            str(item["prompt"]).strip()
                            + " Strictly no text, no letters, no numbers, no watermarks, no logos."
                        ),
                    }
                )

    while len(prompts) < image_count:
        idx = len(prompts) + 1
        prompts.append(
            {
                "index": str(idx),
                "alt_text": f"{fallback_topic} illustration {idx}",
                "prompt": (
                    f"Clean realistic editorial visual representing {fallback_topic}, "
                    f"natural lighting, modern composition, angle {idx}. "
                    "Strictly no text, no letters, no watermarks, no logos."
                ),
            }
        )
    return prompts[:image_count]


def generate_and_save_images(
    ai_provider: AIProvider,
    image_prompts: list[dict[str, str]],
    images_dir: Path,
    image_format: str = "PNG",
    logo_path: Optional[Path] = None,
    website_url: str = "",
    primary_color: str = "#2563EB",
) -> list[dict[str, Any]]:
    """Generate each image separately, validate via Pillow, and save to Images/ folder."""
    images_dir.mkdir(parents=True, exist_ok=True)
    fmt = "JPEG" if image_format.upper() in {"JPG", "JPEG"} else "PNG"
    ext = "jpg" if fmt == "JPEG" else "png"

    results: list[dict[str, Any]] = []
    for idx, item in enumerate(image_prompts, start=1):
        file_name = f"Image_{idx:02d}.{ext}"
        file_path = images_dir / file_name
        prompt_text = item["prompt"]
        alt_text = item.get("alt_text", f"Article visual {idx}")

        try:
            raw_bytes = ai_provider.generate_image_bytes(prompt_text, size="1024x1024")
            with Image.open(BytesIO(raw_bytes)) as pil_img:
                if fmt == "JPEG" and pil_img.mode in ("RGBA", "P"):
                    pil_img = pil_img.convert("RGB")
                elif fmt == "PNG" and pil_img.mode not in ("RGB", "RGBA"):
                    pil_img = pil_img.convert("RGB")
                pil_img = brand_image_with_logo_and_link(
                    pil_img,
                    logo_path=logo_path,
                    website_url=website_url,
                    primary_color=primary_color,
                )
                pil_img.save(file_path, format=fmt)

            if not file_path.exists() or file_path.stat().st_size == 0:
                raise RuntimeError("Saved image file is empty.")

            results.append(
                {
                    "image_index": idx,
                    "file_name": file_name,
                    "file_path": str(file_path),
                    "prompt_used": prompt_text,
                    "alt_text": alt_text,
                    "status": "completed",
                    "error_message": "",
                }
            )
        except Exception as exc:
            results.append(
                {
                    "image_index": idx,
                    "file_name": file_name,
                    "file_path": str(file_path),
                    "prompt_used": prompt_text,
                    "alt_text": alt_text,
                    "status": "failed",
                    "error_message": str(exc),
                }
            )

    return results
