from __future__ import annotations

import json
import random
import threading
from typing import Any, Optional

from pptx.dml.color import RGBColor
from sqlalchemy.orm import Session

from backend.app.models.entities import PptGenerationHistory, Project

# 10 distinct light-themed PPT design patterns available for dynamic rotation across every project.
DESIGN_PATTERNS: list[dict[str, Any]] = [
    {
        "id": "editorial_magazine",
        "name": "Editorial Magazine",
        "layout_style": "centered_editorial",
        "font_title": "Georgia",
        "font_body": "Calibri",
        "bg_hero": "#FDF8F3",
        "bg_content": "#FFFDF9",
        "card_bg": "#FFFFFF",
        "card_border": "#E7DACB",
        "primary": "#B91C1C",
        "secondary": "#44403C",
        "accent": "#D97706",
        "slides": {
            "slide_1": "floating_card_hero",
            "slide_2": "summary_table",
            "slide_3": "stepped_timeline",
            "slide_4": "two_col_grid",
            "slide_5": "centered_framed_cta",
        },
    },
    {
        "id": "minimalist_split",
        "name": "Minimalist Split Layout",
        "layout_style": "sidebar_accent",
        "font_title": "Calibri",
        "font_body": "Segoe UI",
        "bg_hero": "#F8FAFC",
        "bg_content": "#FFFFFF",
        "card_bg": "#F8FAFC",
        "card_border": "#CBD5E1",
        "primary": "#0F766E",
        "secondary": "#1E293B",
        "accent": "#0284C7",
        "slides": {
            "slide_1": "split_color_hero",
            "slide_2": "left_image_cards",
            "slide_3": "vertical_pillars",
            "slide_4": "left_image_checklist",
            "slide_5": "split_fifty_cta",
        },
    },
    {
        "id": "visual_storytelling",
        "name": "Visual Storytelling",
        "layout_style": "magazine_split",
        "font_title": "Palatino Linotype",
        "font_body": "Tahoma",
        "bg_hero": "#FAF5FF",
        "bg_content": "#FDF8FF",
        "card_bg": "#FFFFFF",
        "card_border": "#E9D5FF",
        "primary": "#9333EA",
        "secondary": "#581C87",
        "accent": "#EC4899",
        "slides": {
            "slide_1": "top_band_split",
            "slide_2": "left_image_cards",
            "slide_3": "staggered_steps",
            "slide_4": "left_image_checklist",
            "slide_5": "banner_cta",
        },
    },
    {
        "id": "infographic_presentation",
        "name": "Infographic Presentation",
        "layout_style": "geometric_bold",
        "font_title": "Century Gothic",
        "font_body": "Calibri",
        "bg_hero": "#EFF6FF",
        "bg_content": "#F8FAFC",
        "card_bg": "#FFFFFF",
        "card_border": "#BFDBFE",
        "primary": "#2563EB",
        "secondary": "#1E3A8A",
        "accent": "#10B981",
        "slides": {
            "slide_1": "geometric_hero",
            "slide_2": "stacked_cards",
            "slide_3": "circular_step_rows",
            "slide_4": "infographic_bars",
            "slide_5": "banner_cta",
        },
    },
    {
        "id": "asymmetric_geometric",
        "name": "Asymmetric Geometric",
        "layout_style": "dark_modern",
        "font_title": "Segoe UI",
        "font_body": "Segoe UI",
        "bg_hero": "#F0F9FF",
        "bg_content": "#F8FAFC",
        "card_bg": "#FFFFFF",
        "card_border": "#BAE6FD",
        "primary": "#0284C7",
        "secondary": "#0C4A6E",
        "accent": "#14B8A6",
        "slides": {
            "slide_1": "left_image_hero",
            "slide_2": "two_col_matrix",
            "slide_3": "vertical_pillars",
            "slide_4": "infographic_bars",
            "slide_5": "split_fifty_cta",
        },
    },
    {
        "id": "clean_corporate_cards",
        "name": "Clean Corporate Cards",
        "layout_style": "corporate_blue",
        "font_title": "Corbel",
        "font_body": "Calibri",
        "bg_hero": "#E2E8F0",
        "bg_content": "#F1F5F9",
        "card_bg": "#FFFFFF",
        "card_border": "#BFDBFE",
        "primary": "#3B82F6",
        "secondary": "#1E40AF",
        "accent": "#6366F1",
        "slides": {
            "slide_1": "floating_card_hero",
            "slide_2": "stacked_cards",
            "slide_3": "vertical_pillars",
            "slide_4": "takeaway_table",
            "slide_5": "centered_framed_cta",
        },
    },
    {
        "id": "photography_showcase",
        "name": "Photography Showcase",
        "layout_style": "warm_craft",
        "font_title": "Cambria",
        "font_body": "Segoe UI",
        "bg_hero": "#FFF7ED",
        "bg_content": "#FFFBEB",
        "card_bg": "#FFFFFF",
        "card_border": "#FED7AA",
        "primary": "#EA580C",
        "secondary": "#9A3412",
        "accent": "#0D9488",
        "slides": {
            "slide_1": "top_band_split",
            "slide_2": "left_image_cards",
            "slide_3": "vertical_pillars",
            "slide_4": "left_image_grid",
            "slide_5": "banner_cta",
        },
    },
    {
        "id": "timeline_and_journey",
        "name": "Timeline and Journey",
        "layout_style": "tech_grid",
        "font_title": "Trebuchet MS",
        "font_body": "Verdana",
        "bg_hero": "#ECFDF5",
        "bg_content": "#F4FDF8",
        "card_bg": "#FFFFFF",
        "card_border": "#A7F3D0",
        "primary": "#059669",
        "secondary": "#065F46",
        "accent": "#F59E0B",
        "slides": {
            "slide_1": "split_right_image",
            "slide_2": "two_col_matrix",
            "slide_3": "stepped_timeline",
            "slide_4": "left_image_checklist",
            "slide_5": "split_fifty_cta",
        },
    },
    {
        "id": "modern_organic",
        "name": "Modern Organic",
        "layout_style": "classic_split",
        "font_title": "Cambria",
        "font_body": "Calibri",
        "bg_hero": "#FEF2F2",
        "bg_content": "#FFF7F7",
        "card_bg": "#FFFFFF",
        "card_border": "#FECACA",
        "primary": "#E11D48",
        "secondary": "#881337",
        "accent": "#0EA5E9",
        "slides": {
            "slide_1": "geometric_hero",
            "slide_2": "stacked_cards",
            "slide_3": "circular_step_rows",
            "slide_4": "two_col_grid",
            "slide_5": "banner_cta",
        },
    },
    {
        "id": "modern_swiss_grid",
        "name": "Modern Swiss Grid",
        "layout_style": "minimal_swiss",
        "font_title": "Arial",
        "font_body": "Arial",
        "bg_hero": "#FFFFFF",
        "bg_content": "#FAFAFA",
        "card_bg": "#FFFFFF",
        "card_border": "#D4D4D8",
        "primary": "#DC2626",
        "secondary": "#27272A",
        "accent": "#EA580C",
        "slides": {
            "slide_1": "swiss_headline",
            "slide_2": "numbered_matrix",
            "slide_3": "process_table",
            "slide_4": "two_col_grid",
            "slide_5": "split_fifty_cta",
        },
    },
]


def _hex_to_rgb(hex_color: str, fallback: tuple[int, int, int]) -> RGBColor:
    clean = (hex_color or "").lstrip("#")
    if len(clean) == 6:
        try:
            return RGBColor(int(clean[0:2], 16), int(clean[2:4], 16), int(clean[4:6], 16))
        except ValueError:
            pass
    return RGBColor(*fallback)


def pattern_to_render_dict(pattern: dict[str, Any]) -> dict[str, Any]:
    """Convert a pattern definition into the RGBColor render dictionary expected by layouts.py."""
    return {
        "id": pattern["id"],
        "name": pattern["name"],
        "layout_style": pattern["layout_style"],
        "font_title": pattern["font_title"],
        "font_body": pattern["font_body"],
        "bg_hero": _hex_to_rgb(pattern["bg_hero"], (239, 246, 255)),
        "bg_content": _hex_to_rgb(pattern["bg_content"], (248, 250, 252)),
        "card_bg": _hex_to_rgb(pattern["card_bg"], (255, 255, 255)),
        "card_border": _hex_to_rgb(pattern["card_border"], (191, 219, 254)),
        "primary": _hex_to_rgb(pattern["primary"], (37, 99, 235)),
        "secondary": _hex_to_rgb(pattern["secondary"], (30, 58, 138)),
        "accent": _hex_to_rgb(pattern["accent"], (16, 185, 129)),
        "text_hero": RGBColor(15, 23, 42),
        "text_hero_muted": RGBColor(71, 85, 105),
        "text_body": RGBColor(51, 65, 85),
        "is_dark_content": False,
        "slides": pattern["slides"],
    }


def list_all_design_patterns() -> list[dict[str, Any]]:
    return DESIGN_PATTERNS


def select_pattern_for_project(db: Session, project: Project) -> dict[str, Any]:
    """Randomly select one of the 10 design patterns for the project, avoiding consecutive repeats."""
    last_hist = (
        db.query(PptGenerationHistory)
        .filter(PptGenerationHistory.project_id == project.id)
        .order_by(PptGenerationHistory.id.desc())
        .first()
    )
    last_id = last_hist.template_id if last_hist else None
    candidates = [p for p in DESIGN_PATTERNS if p["id"] != last_id]
    return random.choice(candidates or DESIGN_PATTERNS)


def ensure_project_ppt_templates(_db: Session, _project: Project) -> list[Any]:
    """Compatibility no-op: all 10 dynamic patterns are shared across projects for rotation."""
    return []


_TEMPLATE_LOCK = threading.Lock()
_LAST_TEMPLATE_ID: Optional[str] = None


def pick_random_template() -> dict[str, Any]:
    """Standalone random pattern selector when called without a DB session."""
    global _LAST_TEMPLATE_ID
    with _TEMPLATE_LOCK:
        candidates = [p for p in DESIGN_PATTERNS if p["id"] != _LAST_TEMPLATE_ID]
        chosen = random.choice(candidates or DESIGN_PATTERNS)
        _LAST_TEMPLATE_ID = chosen["id"]
        return pattern_to_render_dict(chosen)


def pattern_as_dashboard_item(pattern: dict[str, Any], project_id: int) -> dict[str, Any]:
    return {
        "template_id": pattern["id"],
        "project_id": project_id,
        "template_name": pattern["name"],
        "design_configuration": {
            "font_title": pattern["font_title"],
            "font_body": pattern["font_body"],
            "bg_hero": pattern["bg_hero"],
            "bg_content": pattern["bg_content"],
            "card_bg": pattern["card_bg"],
            "card_border": pattern["card_border"],
            "primary": pattern["primary"],
            "secondary": pattern["secondary"],
            "accent": pattern["accent"],
            "text_hero": "#0F172A",
        },
        "layout_configuration": {
            "layout_style": pattern["layout_style"],
            **pattern["slides"],
        },
        "status": "active",
        "created_at": "",
    }
