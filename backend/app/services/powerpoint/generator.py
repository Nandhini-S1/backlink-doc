from __future__ import annotations

import random
from pathlib import Path
from typing import Any, Optional

from pptx import Presentation
from pptx.util import Inches

from backend.app.services.ai.provider import AIProvider

from .layouts import (
    render_slide_1,
    render_slide_2,
    render_slide_3,
    render_slide_4,
    render_slide_5,
)
from .templates import pick_random_template


def generate_ppt_structure(ai_provider: AIProvider, rendered_ppt_prompt: str) -> dict[str, Any]:
    """Generate the 5-slide structured outline strictly from the approved article content."""
    system_prompt = (
        "You are a presentation architect designing a crisp, video-ready 5-slide deck "
        "from an approved article. Keep text concise, scannable, and editable. Return strict JSON."
    )
    data = ai_provider.generate_json(
        system_prompt=system_prompt,
        user_prompt=rendered_ppt_prompt,
        temperature=0.5,
    )
    # Normalize required keys so exactly 5 slides always build cleanly
    return {
        "slide_1": data.get("slide_1") or {"title": "Overview", "subtitle": "Key Insights"},
        "slide_2": data.get("slide_2") or {"heading": "Key Information", "sections": []},
        "slide_3": data.get("slide_3") or {"heading": "Step-by-Step Process", "steps": []},
        "slide_4": data.get("slide_4") or {"heading": "Key Benefits", "points": []},
        "slide_5": data.get("slide_5") or {
            "heading": "Next Steps",
            "closing_message": "Put these practical insights into action.",
            "cta_text": "Visit our website to learn more.",
        },
    }


def build_presentation_pptx(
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
    template_config: Optional[dict[str, Any]] = None,
) -> Path:
    """Create a 5-slide, 16:9, fully editable, video-optimized PowerPoint (.pptx) deck using the project's template."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]

    tpl = template_config or pick_random_template()
    valid_imgs = [p for p in (image_paths or []) if p.exists()]
    if len(valid_imgs) > 1:
        random.shuffle(valid_imgs)

    render_slide_1(
        prs.slides.add_slide(blank_layout),
        tpl,
        ppt_data.get("slide_1", {}),
        project_name=project_name,
        website_url=website_url,
        blog_url=blog_url,
        logo_path=logo_path,
        hero_img=valid_imgs[0] if len(valid_imgs) >= 1 else None,
    )
    render_slide_2(
        prs.slides.add_slide(blank_layout),
        tpl,
        ppt_data.get("slide_2", {}),
        project_name=project_name,
        website_url=website_url,
        blog_url=blog_url,
        logo_path=logo_path,
        slide_img=valid_imgs[1] if len(valid_imgs) >= 2 else None,
    )
    render_slide_3(
        prs.slides.add_slide(blank_layout),
        tpl,
        ppt_data.get("slide_3", {}),
        project_name=project_name,
        website_url=website_url,
        blog_url=blog_url,
        logo_path=logo_path,
        slide_img=valid_imgs[2] if len(valid_imgs) >= 3 else None,
    )
    render_slide_4(
        prs.slides.add_slide(blank_layout),
        tpl,
        ppt_data.get("slide_4", {}),
        project_name=project_name,
        website_url=website_url,
        blog_url=blog_url,
        logo_path=logo_path,
        slide_img=valid_imgs[3] if len(valid_imgs) >= 4 else None,
    )
    render_slide_5(
        prs.slides.add_slide(blank_layout),
        tpl,
        ppt_data.get("slide_5", {}),
        project_name=project_name,
        website_url=website_url,
        blog_url=blog_url,
        logo_path=logo_path,
    )

    if len(prs.slides) != 5:
        raise RuntimeError(f"Expected 5 slides, got {len(prs.slides)}.")

    prs.save(str(output_path))
    if not output_path.exists() or output_path.stat().st_size == 0:
        raise RuntimeError("Generated PPTX file is missing or empty.")
    return output_path
