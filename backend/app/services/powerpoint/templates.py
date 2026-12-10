from __future__ import annotations

import hashlib
import json
import random
import threading
from typing import Any, Optional

from pptx.dml.color import RGBColor
from sqlalchemy.orm import Session

from backend.app.core.security import sanitize_folder_segment
from backend.app.models.entities import PptGenerationHistory, Project, ProjectPptTemplate

# 10 distinct light-themed base archetypes rotated & uniquely customized per project
# so each project owns 5 exclusive templates with distinct layouts, fonts, and colors.
_LAYOUT_ARCHETYPES: list[dict[str, Any]] = [
    {
        "key": "classic_split",
        "label": "Executive Split",
        "font_title": "Calibri",
        "font_body": "Calibri",
        "motif": "top_strip",
        "shape": "rounded",
        "slide_1": "split_right_image",
        "slide_2": "stacked_cards",
        "slide_3": "vertical_pillars",
        "slide_4": "two_col_grid",
        "slide_5": "banner_cta",
    },
    {
        "key": "centered_editorial",
        "label": "Editorial Table",
        "font_title": "Georgia",
        "font_body": "Calibri",
        "motif": "top_rule",
        "shape": "rounded",
        "slide_1": "floating_card_hero",
        "slide_2": "summary_table",
        "slide_3": "stepped_timeline",
        "slide_4": "two_col_grid",
        "slide_5": "centered_framed_cta",
    },
    {
        "key": "sidebar_accent",
        "label": "Sidebar Checklist",
        "font_title": "Trebuchet MS",
        "font_body": "Verdana",
        "motif": "left_sidebar",
        "shape": "rounded",
        "slide_1": "split_color_hero",
        "slide_2": "two_col_matrix",
        "slide_3": "circular_step_rows",
        "slide_4": "left_image_checklist",
        "slide_5": "split_fifty_cta",
    },
    {
        "key": "minimal_swiss",
        "label": "Swiss Grid & Table",
        "font_title": "Arial",
        "font_body": "Arial",
        "motif": "sharp_rule",
        "shape": "sharp",
        "slide_1": "swiss_headline",
        "slide_2": "numbered_matrix",
        "slide_3": "process_table",
        "slide_4": "two_col_grid",
        "slide_5": "split_fifty_cta",
    },
    {
        "key": "geometric_bold",
        "label": "Infographic Bars",
        "font_title": "Century Gothic",
        "font_body": "Calibri",
        "motif": "circle_corner",
        "shape": "pill",
        "slide_1": "geometric_hero",
        "slide_2": "stacked_cards",
        "slide_3": "circular_step_rows",
        "slide_4": "infographic_bars",
        "slide_5": "banner_cta",
    },
    {
        "key": "magazine_split",
        "label": "Magazine Left-Visual",
        "font_title": "Palatino Linotype",
        "font_body": "Tahoma",
        "motif": "top_strip",
        "shape": "rounded",
        "slide_1": "top_band_split",
        "slide_2": "left_image_cards",
        "slide_3": "staggered_steps",
        "slide_4": "left_image_checklist",
        "slide_5": "banner_cta",
    },
    {
        "key": "corporate_blue",
        "label": "Corporate Matrix",
        "font_title": "Corbel",
        "font_body": "Calibri",
        "motif": "top_strip",
        "shape": "rounded",
        "slide_1": "floating_card_hero",
        "slide_2": "two_col_matrix",
        "slide_3": "stepped_timeline",
        "slide_4": "takeaway_table",
        "slide_5": "centered_framed_cta",
    },
    {
        "key": "warm_craft",
        "label": "Warm Split Craft",
        "font_title": "Cambria",
        "font_body": "Segoe UI",
        "motif": "top_strip",
        "shape": "rounded",
        "slide_1": "top_band_split",
        "slide_2": "two_col_matrix",
        "slide_3": "vertical_pillars",
        "slide_4": "left_image_grid",
        "slide_5": "banner_cta",
    },
    {
        "key": "tech_grid",
        "label": "Blueprint Table",
        "font_title": "Consolas",
        "font_body": "Segoe UI",
        "motif": "header_band",
        "shape": "rounded",
        "slide_1": "split_right_image",
        "slide_2": "summary_table",
        "slide_3": "vertical_pillars",
        "slide_4": "two_col_grid",
        "slide_5": "banner_cta",
    },
    {
        "key": "dark_modern",
        "label": "Asymmetric Infographic",
        "font_title": "Segoe UI",
        "font_body": "Segoe UI",
        "motif": "top_strip",
        "shape": "rounded",
        "slide_1": "left_image_hero",
        "slide_2": "left_image_cards",
        "slide_3": "vertical_pillars",
        "slide_4": "infographic_bars",
        "slide_5": "split_fifty_cta",
    },
]

# Light-only curated color harmonies (zero dark slide backgrounds)
_LIGHT_PALETTES: list[dict[str, tuple[int, int, int]]] = [
    {"bg_hero": (239, 246, 255), "bg_content": (248, 250, 252), "card_bg": (255, 255, 255), "card_border": (191, 219, 254), "primary": (37, 99, 235), "secondary": (30, 58, 138), "accent": (16, 185, 129)},
    {"bg_hero": (253, 248, 243), "bg_content": (255, 253, 249), "card_bg": (255, 255, 255), "card_border": (231, 218, 203), "primary": (185, 28, 28), "secondary": (68, 64, 60), "accent": (217, 119, 6)},
    {"bg_hero": (236, 253, 245), "bg_content": (244, 253, 248), "card_bg": (255, 255, 255), "card_border": (167, 243, 208), "primary": (5, 150, 105), "secondary": (6, 95, 70), "accent": (245, 158, 11)},
    {"bg_hero": (250, 245, 255), "bg_content": (253, 248, 255), "card_bg": (255, 255, 255), "card_border": (233, 213, 255), "primary": (147, 51, 234), "secondary": (88, 28, 135), "accent": (236, 72, 153)},
    {"bg_hero": (224, 242, 254), "bg_content": (240, 249, 255), "card_bg": (255, 255, 255), "card_border": (186, 230, 253), "primary": (2, 132, 199), "secondary": (12, 74, 110), "accent": (20, 184, 166)},
    {"bg_hero": (255, 237, 213), "bg_content": (255, 247, 237), "card_bg": (255, 255, 255), "card_border": (254, 215, 170), "primary": (234, 88, 12), "secondary": (154, 52, 18), "accent": (13, 148, 136)},
    {"bg_hero": (238, 242, 255), "bg_content": (245, 247, 255), "card_bg": (255, 255, 255), "card_border": (165, 180, 252), "primary": (79, 70, 229), "secondary": (49, 46, 129), "accent": (14, 165, 233)},
    {"bg_hero": (255, 255, 255), "bg_content": (250, 250, 250), "card_bg": (255, 255, 255), "card_border": (212, 212, 216), "primary": (220, 38, 38), "secondary": (39, 39, 42), "accent": (234, 88, 12)},
]


def _hex_to_tuple(hex_color: str, fallback: tuple[int, int, int]) -> tuple[int, int, int]:
    clean = (hex_color or "").lstrip("#")
    if len(clean) == 6:
        try:
            return tuple(int(clean[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
        except ValueError:
            pass
    return fallback


def _tint(rgb: tuple[int, int, int], amount: float = 0.90) -> tuple[int, int, int]:
    return tuple(int(rgb[i] + (255 - rgb[i]) * amount) for i in range(3))  # type: ignore[return-value]


def _tuple_to_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def generate_exclusive_templates_for_project(
    *,
    project_id: int,
    project_name: str,
    primary_color: str = "#2563EB",
    secondary_color: str = "#0F172A",
    accent_color: str = "#10B981",
) -> list[dict[str, Any]]:
    """Build 5 completely unique, project-exclusive PPT template definitions."""
    seed_hex = hashlib.sha256(f"{project_id}:{project_name}".encode("utf-8")).hexdigest()
    seed_int = int(seed_hex[:8], 16)
    rng = random.Random(seed_int)

    archetypes = list(_LAYOUT_ARCHETYPES)
    rng.shuffle(archetypes)
    chosen_archetypes = archetypes[:5]

    palettes = list(_LIGHT_PALETTES)
    rng.shuffle(palettes)

    proj_p = _hex_to_tuple(primary_color, (37, 99, 235))
    proj_a = _hex_to_tuple(accent_color, (16, 185, 129))
    slug = sanitize_folder_segment(project_name, fallback="Project").upper()[:14]

    specs: list[dict[str, Any]] = []
    for idx, arch in enumerate(chosen_archetypes, start=1):
        pal = dict(palettes[idx % len(palettes)])
        if idx == 1:
            # Blend Design 1 with a bright tint of the project's own brand colors
            pal["primary"] = proj_p
            pal["accent"] = proj_a
            pal["bg_hero"] = _tint(proj_p, 0.92)
            pal["bg_content"] = _tint(proj_p, 0.96)
            pal["card_border"] = _tint(proj_p, 0.72)

        tpl_id = f"TPL-{slug}-{project_id}-{idx:02d}-{seed_hex[idx * 2 : idx * 2 + 4].upper()}"
        tpl_name = f"{project_name} Design {idx} — {arch['label']}"

        design_cfg = {
            "font_title": arch["font_title"],
            "font_body": arch["font_body"],
            "motif": arch["motif"],
            "shape": arch["shape"],
            "bg_hero": _tuple_to_hex(pal["bg_hero"]),
            "bg_content": _tuple_to_hex(pal["bg_content"]),
            "card_bg": _tuple_to_hex(pal["card_bg"]),
            "card_border": _tuple_to_hex(pal["card_border"]),
            "primary": _tuple_to_hex(pal["primary"]),
            "secondary": _tuple_to_hex(pal["secondary"]),
            "accent": _tuple_to_hex(pal["accent"]),
            "text_hero": "#0F172A",
            "text_hero_muted": "#475569",
            "text_body": "#334155",
            "is_dark_content": False,
        }
        layout_cfg = {
            "layout_style": arch["key"],
            "slide_1": arch["slide_1"],
            "slide_2": arch["slide_2"],
            "slide_3": arch["slide_3"],
            "slide_4": arch["slide_4"],
            "slide_5": arch["slide_5"],
        }
        specs.append(
            {
                "template_id": tpl_id,
                "template_name": tpl_name,
                "design_configuration": design_cfg,
                "layout_configuration": layout_cfg,
            }
        )
    return specs


def ensure_project_ppt_templates(db: Session, project: Project) -> list[ProjectPptTemplate]:
    """Ensure the given project has exactly 5 active exclusive PPT templates in the DB."""
    existing = (
        db.query(ProjectPptTemplate)
        .filter(ProjectPptTemplate.project_id == project.id, ProjectPptTemplate.status == "active")
        .order_by(ProjectPptTemplate.id.asc())
        .all()
    )
    if len(existing) >= 5:
        return existing[:5]

    branding = project.branding
    specs = generate_exclusive_templates_for_project(
        project_id=project.id,
        project_name=project.name,
        primary_color=branding.primary_color if branding else "#2563EB",
        secondary_color=branding.secondary_color if branding else "#0F172A",
        accent_color=branding.accent_color if branding else "#10B981",
    )
    existing_ids = {t.template_id for t in existing}
    for spec in specs:
        if len(existing) >= 5:
            break
        if spec["template_id"] in existing_ids:
            continue
        row = ProjectPptTemplate(
            template_id=spec["template_id"],
            project_id=project.id,
            template_name=spec["template_name"],
            design_configuration=json.dumps(spec["design_configuration"]),
            layout_configuration=json.dumps(spec["layout_configuration"]),
            status="active",
        )
        db.add(row)
        existing.append(row)
    db.flush()
    return existing[:5]


def select_project_ppt_template(db: Session, project: Project) -> ProjectPptTemplate:
    """Randomly pick one of the project's 5 exclusive templates, avoiding immediate repeat."""
    pool = ensure_project_ppt_templates(db, project)
    last_hist = (
        db.query(PptGenerationHistory)
        .filter(PptGenerationHistory.project_id == project.id)
        .order_by(PptGenerationHistory.id.desc())
        .first()
    )
    last_id = last_hist.template_id if last_hist else None
    candidates = [t for t in pool if t.template_id != last_id]
    chosen = random.choice(candidates or pool)
    if chosen.project_id != project.id:
        raise ValueError("Template ownership validation failed: template does not belong to this project.")
    return chosen


def template_row_to_render_dict(row: ProjectPptTemplate) -> dict[str, Any]:
    """Convert a ProjectPptTemplate DB row into the RGBColor render config used by layouts.py."""
    design = json.loads(row.design_configuration or "{}")
    layout = json.loads(row.layout_configuration or "{}")

    def rgb(key: str, fallback: tuple[int, int, int]) -> RGBColor:
        return RGBColor(*_hex_to_tuple(str(design.get(key, "")), fallback))

    return {
        "id": row.template_id,
        "name": row.template_name,
        "layout_style": layout.get("layout_style", "classic_split"),
        "font_title": design.get("font_title", "Calibri"),
        "font_body": design.get("font_body", "Calibri"),
        "bg_hero": rgb("bg_hero", (239, 246, 255)),
        "bg_content": rgb("bg_content", (248, 250, 252)),
        "card_bg": rgb("card_bg", (255, 255, 255)),
        "card_border": rgb("card_border", (191, 219, 254)),
        "primary": rgb("primary", (37, 99, 235)),
        "secondary": rgb("secondary", (30, 58, 138)),
        "accent": rgb("accent", (16, 185, 129)),
        "text_hero": rgb("text_hero", (15, 23, 42)),
        "text_hero_muted": rgb("text_hero_muted", (71, 85, 105)),
        "text_body": rgb("text_body", (51, 65, 85)),
        "is_dark_content": False,
    }


_TEMPLATE_LOCK = threading.Lock()
_LAST_TEMPLATE_ID: Optional[str] = None


def pick_random_template() -> dict[str, Any]:
    """Fallback standalone random template selector when called outside a DB session."""
    global _LAST_TEMPLATE_ID
    with _TEMPLATE_LOCK:
        specs = generate_exclusive_templates_for_project(project_id=0, project_name="Default")
        candidates = [s for s in specs if s["template_id"] != _LAST_TEMPLATE_ID]
        chosen = random.choice(candidates or specs)
        _LAST_TEMPLATE_ID = chosen["template_id"]
        dummy = ProjectPptTemplate(
            template_id=chosen["template_id"],
            project_id=0,
            template_name=chosen["template_name"],
            design_configuration=json.dumps(chosen["design_configuration"]),
            layout_configuration=json.dumps(chosen["layout_configuration"]),
        )
        return template_row_to_render_dict(dummy)
