from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt


def apply_slide_bg(slide, bg_rgb: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = bg_rgb


def place_picture(
    slide,
    img_path: Optional[Path],
    left: Inches,
    top: Inches,
    max_w: Inches,
    max_h: Inches,
    blog_url: str = "",
) -> None:
    if not img_path or not img_path.exists():
        return
    pic = slide.shapes.add_picture(str(img_path), left, top, width=max_w)
    if pic.height > max_h:
        ratio = float(max_h) / float(pic.height)
        pic.height = max_h
        pic.width = int(pic.width * ratio)
    if blog_url:
        pic.click_action.hyperlink.address = blog_url


def add_hyperlink_line(
    slide,
    left: Inches,
    top: Inches,
    width: Inches,
    height: Inches,
    label: str,
    url: str,
    link_rgb: RGBColor,
    font_size: int = 12,
    label_rgb: Optional[RGBColor] = None,
    font_name: str = "Calibri",
) -> None:
    if not url:
        return
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    r_lbl = p.add_run()
    r_lbl.text = f"{label}: "
    r_lbl.font.name = font_name
    r_lbl.font.size = Pt(font_size)
    r_lbl.font.bold = True
    r_lbl.font.color.rgb = label_rgb or RGBColor(51, 65, 85)

    r_url = p.add_run()
    r_url.text = url
    r_url.font.name = font_name
    r_url.font.size = Pt(font_size)
    r_url.font.bold = True
    r_url.font.underline = True
    r_url.font.color.rgb = link_rgb
    r_url.hyperlink.address = url


def add_table_block(
    slide,
    headers: list[str],
    rows: list[list[str]],
    left: Inches,
    top: Inches,
    width: Inches,
    height: Inches,
    *,
    header_bg: RGBColor,
    row_bg: RGBColor,
    alt_bg: RGBColor,
    text_rgb: RGBColor,
    font_name: str,
) -> None:
    n_rows = len(rows) + 1
    n_cols = len(headers)
    table_shape = slide.shapes.add_table(n_rows, n_cols, left, top, width, height)
    table = table_shape.table

    for c_idx, h_text in enumerate(headers):
        cell = table.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = header_bg
        p = cell.text_frame.paragraphs[0]
        r = p.add_run()
        r.text = h_text
        r.font.name = font_name
        r.font.size = Pt(14)
        r.font.bold = True
        r.font.color.rgb = RGBColor(255, 255, 255)

    for r_idx, row_vals in enumerate(rows, start=1):
        bg = row_bg if r_idx % 2 == 1 else alt_bg
        for c_idx, val in enumerate(row_vals):
            cell = table.cell(r_idx, c_idx)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            p = cell.text_frame.paragraphs[0]
            r = p.add_run()
            r.text = val
            r.font.name = font_name
            r.font.size = Pt(13)
            r.font.bold = (c_idx == 0)
            r.font.color.rgb = text_rgb


def add_slide_chrome(
    slide,
    tpl: dict[str, Any],
    project_name: str,
    logo_path: Optional[Path],
    *,
    is_hero: bool,
    slide_num: int,
) -> float:
    """Apply template background, decorative motif, logo, and slide badge. Returns content left margin in inches."""
    style = tpl["layout_style"]
    primary = tpl["primary"]
    accent = tpl["accent"]
    title_color = tpl["text_hero"] if is_hero else tpl["secondary"]
    bg_rgb = tpl["bg_hero"] if is_hero else tpl["bg_content"]
    apply_slide_bg(slide, bg_rgb)

    left_margin = 0.6

    if style == "sidebar_accent" and not is_hero:
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0.92), Inches(0.38), Inches(6.58))
        bar.fill.solid()
        bar.fill.fore_color.rgb = primary
        bar.line.fill.background()
        left_margin = 0.65
    elif style == "geometric_bold":
        circ = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(11.4), Inches(-1.2), Inches(3.2), Inches(3.2))
        circ.fill.solid()
        circ.fill.fore_color.rgb = accent if is_hero else tpl["card_border"]
        circ.line.fill.background()
    elif style in ("minimal_swiss", "centered_editorial"):
        rule = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.6), Inches(0.92), Inches(12.13), Inches(0.04))
        rule.fill.solid()
        rule.fill.fore_color.rgb = primary
        rule.line.fill.background()
    elif style == "tech_grid":
        bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.90))
        bar.fill.solid()
        bar.fill.fore_color.rgb = tpl["card_border"]
        bar.line.fill.background()
    else:
        strip = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.12))
        strip.fill.solid()
        strip.fill.fore_color.rgb = primary
        strip.line.fill.background()

    # Fixed logo position & size across all 10 patterns
    logo_x = Inches(0.6)
    if logo_path and logo_path.exists():
        pic_logo = slide.shapes.add_picture(str(logo_path), logo_x, Inches(0.18), height=Inches(0.58))
        if pic_logo.width > Inches(2.5):
            ratio = Inches(2.5) / float(pic_logo.width)
            pic_logo.width = Inches(2.5)
            pic_logo.height = int(pic_logo.height * ratio)
    else:
        badge = slide.shapes.add_textbox(logo_x, Inches(0.22), Inches(4.5), Inches(0.45))
        r = badge.text_frame.paragraphs[0].add_run()
        r.text = project_name
        r.font.name = tpl["font_title"]
        r.font.size = Pt(17)
        r.font.bold = True
        r.font.color.rgb = title_color

    pill_shape = MSO_SHAPE.RECTANGLE if style == "minimal_swiss" else MSO_SHAPE.ROUNDED_RECTANGLE
    pill = slide.shapes.add_shape(pill_shape, Inches(11.45), Inches(0.22), Inches(1.28), Inches(0.40))
    pill.fill.solid()
    pill.fill.fore_color.rgb = primary
    pill.line.fill.background()
    p_pill = pill.text_frame.paragraphs[0]
    p_pill.alignment = PP_ALIGN.CENTER
    r_pill = p_pill.add_run()
    r_pill.text = f"0{slide_num} / 05"
    r_pill.font.name = tpl["font_body"]
    r_pill.font.size = Pt(12)
    r_pill.font.bold = True
    r_pill.font.color.rgb = RGBColor(255, 255, 255)

    return left_margin


def render_slide_1(
    slide,
    tpl: dict[str, Any],
    s1_data: dict[str, Any],
    *,
    project_name: str,
    website_url: str,
    blog_url: str,
    logo_path: Optional[Path],
    hero_img: Optional[Path],
) -> None:
    lm = add_slide_chrome(slide, tpl, project_name, logo_path, is_hero=True, slide_num=1)
    style = tpl["layout_style"]
    font_title, font_body = tpl["font_title"], tpl["font_body"]
    hero_text, hero_muted = tpl["text_hero"], tpl["text_hero_muted"]
    accent, primary = tpl["accent"], tpl["primary"]

    title_txt = str(s1_data.get("title", project_name))
    sub_txt = str(s1_data.get("subtitle", ""))

    if style in ("centered_editorial", "corporate_blue"):
        card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(0.8), Inches(1.20), Inches(11.73), Inches(4.20))
        card.fill.solid()
        card.fill.fore_color.rgb = tpl["card_bg"]
        card.line.color.rgb = primary
        card.line.width = Pt(2)

        t_w = Inches(6.6) if hero_img else Inches(10.8)
        tb = slide.shapes.add_textbox(Inches(1.15), Inches(1.50), t_w, Inches(2.1))
        tb.text_frame.word_wrap = True
        r1 = tb.text_frame.paragraphs[0].add_run()
        r1.text = title_txt
        r1.font.name = font_title
        r1.font.size = Pt(32)
        r1.font.bold = True
        r1.font.color.rgb = tpl["secondary"]

        sb = slide.shapes.add_textbox(Inches(1.15), Inches(3.75), t_w, Inches(1.3))
        sb.text_frame.word_wrap = True
        rs = sb.text_frame.paragraphs[0].add_run()
        rs.text = sub_txt
        rs.font.name = font_body
        rs.font.size = Pt(18)
        rs.font.color.rgb = tpl["text_body"]

        if hero_img:
            place_picture(slide, hero_img, Inches(8.05), Inches(1.45), Inches(4.15), Inches(3.65), blog_url)
    elif style == "dark_modern":
        # Left-image, Right-title asymmetric dark hero
        if hero_img:
            place_picture(slide, hero_img, Inches(lm), Inches(1.30), Inches(5.1), Inches(4.1), blog_url)
        tx = Inches(6.1) if hero_img else Inches(lm)
        tw = Inches(6.6) if hero_img else Inches(11.8)
        tb = slide.shapes.add_textbox(tx, Inches(1.35), tw, Inches(2.3))
        tb.text_frame.word_wrap = True
        r1 = tb.text_frame.paragraphs[0].add_run()
        r1.text = title_txt
        r1.font.name = font_title
        r1.font.size = Pt(35)
        r1.font.bold = True
        r1.font.color.rgb = hero_text

        sb = slide.shapes.add_textbox(tx, Inches(3.85), tw, Inches(1.4))
        sb.text_frame.word_wrap = True
        rs = sb.text_frame.paragraphs[0].add_run()
        rs.text = sub_txt
        rs.font.name = font_body
        rs.font.size = Pt(19)
        rs.font.color.rgb = hero_muted
    elif style in ("magazine_split", "warm_craft"):
        # Top-band hero + bottom content split
        band = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(3.65), Inches(13.333), Inches(3.85))
        band.fill.solid()
        band.fill.fore_color.rgb = tpl["bg_content"]
        band.line.fill.background()

        tb = slide.shapes.add_textbox(Inches(lm), Inches(1.20), Inches(11.8), Inches(2.2))
        tb.text_frame.word_wrap = True
        r1 = tb.text_frame.paragraphs[0].add_run()
        r1.text = title_txt
        r1.font.name = font_title
        r1.font.size = Pt(36)
        r1.font.bold = True
        r1.font.color.rgb = hero_text

        sb = slide.shapes.add_textbox(Inches(lm), Inches(3.90), Inches(7.0), Inches(1.5))
        sb.text_frame.word_wrap = True
        rs = sb.text_frame.paragraphs[0].add_run()
        rs.text = sub_txt
        rs.font.name = font_body
        rs.font.size = Pt(19)
        rs.font.color.rgb = tpl["text_body"]

        if hero_img:
            place_picture(slide, hero_img, Inches(8.1), Inches(3.85), Inches(4.5), Inches(2.7), blog_url)
    else:
        if style == "sidebar_accent":
            panel = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(7.7), Inches(0), Inches(5.633), Inches(7.5))
            panel.fill.solid()
            panel.fill.fore_color.rgb = tpl["bg_content"]
            panel.line.fill.background()

        tb = slide.shapes.add_textbox(Inches(lm), Inches(1.30), Inches(6.8), Inches(2.4))
        tb.text_frame.word_wrap = True
        r1 = tb.text_frame.paragraphs[0].add_run()
        r1.text = title_txt
        r1.font.name = font_title
        r1.font.size = Pt(36)
        r1.font.bold = True
        r1.font.color.rgb = hero_text

        sb = slide.shapes.add_textbox(Inches(lm), Inches(3.85), Inches(6.8), Inches(1.4))
        sb.text_frame.word_wrap = True
        rs = sb.text_frame.paragraphs[0].add_run()
        rs.text = sub_txt
        rs.font.name = font_body
        rs.font.size = Pt(19)
        rs.font.color.rgb = hero_muted

        if hero_img:
            place_picture(slide, hero_img, Inches(8.0), Inches(1.30), Inches(4.65), Inches(3.95), blog_url)

    lbl_c = tpl["text_body"] if style in ("magazine_split", "warm_craft") else hero_muted
    link_rgb = primary if style in ("minimal_swiss", "centered_editorial", "magazine_split", "warm_craft") else accent
    add_hyperlink_line(slide, Inches(lm), Inches(5.75), Inches(7.4), Inches(0.42), "Website", website_url, link_rgb, 14, label_rgb=lbl_c, font_name=font_body)
    add_hyperlink_line(slide, Inches(lm), Inches(6.28), Inches(7.4), Inches(0.42), "Source Blog", blog_url, link_rgb, 13, label_rgb=lbl_c, font_name=font_body)


def render_slide_2(
    slide,
    tpl: dict[str, Any],
    s2_data: dict[str, Any],
    *,
    project_name: str,
    website_url: str,
    blog_url: str,
    logo_path: Optional[Path],
    slide_img: Optional[Path],
) -> None:
    lm = add_slide_chrome(slide, tpl, project_name, logo_path, is_hero=False, slide_num=2)
    style = tpl["layout_style"]
    font_title, font_body = tpl["font_title"], tpl["font_body"]
    primary, secondary, accent = tpl["primary"], tpl["secondary"], tpl["accent"]
    card_bg, body_rgb = tpl["card_bg"], tpl["text_body"]

    hb = slide.shapes.add_textbox(Inches(lm), Inches(1.05), Inches(12.0), Inches(0.65))
    rh = hb.text_frame.paragraphs[0].add_run()
    rh.text = str(s2_data.get("heading", "Key Information"))
    rh.font.name = font_title
    rh.font.size = Pt(28)
    rh.font.bold = True
    rh.font.color.rgb = secondary

    sections = (s2_data.get("sections") or [])[:4] or [{"title": "Overview", "description": "Core takeaways from the article."}]

    if style in ("centered_editorial", "tech_grid"):
        t_w = Inches(7.5) if slide_img else Inches(12.0)
        rows = [[str(s.get("title", ""))[:45], str(s.get("description", ""))[:140]] for s in sections]
        alt = tpl["bg_content"] if not tpl["is_dark_content"] else RGBColor(45, 55, 72)
        add_table_block(
            slide,
            ["Key Topic", "Summary & Insight"],
            rows,
            Inches(lm),
            Inches(1.85),
            t_w,
            Inches(4.55),
            header_bg=primary,
            row_bg=card_bg,
            alt_bg=alt,
            text_rgb=body_rgb,
            font_name=font_body,
        )
        if slide_img:
            place_picture(slide, slide_img, Inches(8.45), Inches(1.85), Inches(4.25), Inches(4.55), blog_url)
    elif style in ("minimal_swiss", "corporate_blue", "sidebar_accent", "warm_craft"):
        grid_w = 7.6 if slide_img else 12.0
        col_w = (grid_w - 0.35) / 2
        shape_type = MSO_SHAPE.RECTANGLE if style == "minimal_swiss" else MSO_SHAPE.ROUNDED_RECTANGLE
        for idx, sec in enumerate(sections):
            col, row = idx % 2, idx // 2
            cx = Inches(lm + col * (col_w + 0.35))
            cy = Inches(1.85 + row * 2.35)
            card = slide.shapes.add_shape(shape_type, cx, cy, Inches(col_w), Inches(2.15))
            card.fill.solid()
            card.fill.fore_color.rgb = card_bg
            card.line.color.rgb = tpl["card_border"]
            card.line.width = Pt(1.5)
            tf = card.text_frame
            tf.word_wrap = True
            tf.margin_left = Inches(0.18)
            tf.margin_right = Inches(0.18)
            tf.margin_top = Inches(0.14)
            r_num = tf.paragraphs[0].add_run()
            r_num.text = f"0{idx + 1}"
            r_num.font.name = font_title
            r_num.font.size = Pt(20)
            r_num.font.bold = True
            r_num.font.color.rgb = primary
            p2 = tf.add_paragraph()
            rt = p2.add_run()
            rt.text = str(sec.get("title", ""))
            rt.font.name = font_title
            rt.font.size = Pt(16)
            rt.font.bold = True
            rt.font.color.rgb = secondary
            p3 = tf.add_paragraph()
            p3.space_before = Pt(4)
            rd = p3.add_run()
            rd.text = str(sec.get("description", ""))
            rd.font.name = font_body
            rd.font.size = Pt(13)
            rd.font.color.rgb = body_rgb
        if slide_img:
            place_picture(slide, slide_img, Inches(8.6), Inches(1.85), Inches(4.1), Inches(4.5), blog_url)
    else:
        img_left = style in ("magazine_split", "dark_modern") and slide_img is not None
        card_x = Inches(5.35) if img_left else Inches(lm)
        card_w = Inches(7.35) if slide_img else Inches(12.0)
        for idx, sec in enumerate(sections):
            top = Inches(1.82 + idx * 1.18)
            card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, card_x, top, card_w, Inches(1.08))
            card.fill.solid()
            card.fill.fore_color.rgb = card_bg
            card.line.color.rgb = accent if idx % 2 else primary
            card.line.width = Pt(1.25)
            tf = card.text_frame
            tf.word_wrap = True
            tf.margin_left = Inches(0.2)
            tf.margin_right = Inches(0.2)
            tf.margin_top = Inches(0.1)
            rt = tf.paragraphs[0].add_run()
            rt.text = str(sec.get("title", f"Point {idx + 1}"))
            rt.font.name = font_title
            rt.font.size = Pt(17)
            rt.font.bold = True
            rt.font.color.rgb = primary
            pd = tf.add_paragraph()
            rd = pd.add_run()
            rd.text = str(sec.get("description", ""))
            rd.font.name = font_body
            rd.font.size = Pt(14)
            rd.font.color.rgb = body_rgb
        if slide_img:
            ix = Inches(lm) if img_left else Inches(8.25)
            place_picture(slide, slide_img, ix, Inches(1.82), Inches(4.4), Inches(4.5), blog_url)

    add_hyperlink_line(slide, Inches(lm), Inches(6.88), Inches(12.0), Inches(0.38), "Website", website_url, primary, 11, label_rgb=body_rgb, font_name=font_body)


def render_slide_3(
    slide,
    tpl: dict[str, Any],
    s3_data: dict[str, Any],
    *,
    project_name: str,
    website_url: str,
    blog_url: str,
    logo_path: Optional[Path],
    slide_img: Optional[Path],
) -> None:
    lm = add_slide_chrome(slide, tpl, project_name, logo_path, is_hero=False, slide_num=3)
    style = tpl["layout_style"]
    font_title, font_body = tpl["font_title"], tpl["font_body"]
    primary, secondary, accent = tpl["primary"], tpl["secondary"], tpl["accent"]
    card_bg, body_rgb = tpl["card_bg"], tpl["text_body"]

    hb = slide.shapes.add_textbox(Inches(lm), Inches(1.05), Inches(12.0), Inches(0.65))
    rh = hb.text_frame.paragraphs[0].add_run()
    rh.text = str(s3_data.get("heading", "Step-by-Step Process"))
    rh.font.name = font_title
    rh.font.size = Pt(28)
    rh.font.bold = True
    rh.font.color.rgb = secondary

    steps = (s3_data.get("steps") or [])[:4] or [
        {"step_number": 1, "title": "Understand", "description": "Identify core priorities."},
        {"step_number": 2, "title": "Plan", "description": "Structure practical actions."},
        {"step_number": 3, "title": "Apply", "description": "Implement consistently."},
    ]

    if style == "minimal_swiss":
        t_w = Inches(8.0) if slide_img else Inches(12.0)
        rows = [[f"STEP {st.get('step_number', i + 1)}", str(st.get("title", "")), str(st.get("description", ""))] for i, st in enumerate(steps)]
        add_table_block(
            slide,
            ["Step", "Action", "Details"],
            rows,
            Inches(lm),
            Inches(1.90),
            t_w,
            Inches(4.3),
            header_bg=secondary,
            row_bg=card_bg,
            alt_bg=RGBColor(255, 255, 255),
            text_rgb=body_rgb,
            font_name=font_body,
        )
        if slide_img:
            place_picture(slide, slide_img, Inches(8.95), Inches(1.90), Inches(3.75), Inches(4.3), blog_url)
    elif style in ("centered_editorial", "corporate_blue", "magazine_split"):
        total_w = 8.0 if slide_img else 12.0
        n = len(steps)
        cw = (total_w - 0.3 * (n - 1)) / n
        for idx, st in enumerate(steps):
            lx = Inches(lm + idx * (cw + 0.3))
            ty = Inches(1.90 + (idx % 2 if style == "magazine_split" else idx) * 0.35)
            card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, lx, ty, Inches(cw), Inches(3.4))
            card.fill.solid()
            card.fill.fore_color.rgb = card_bg
            card.line.color.rgb = primary
            card.line.width = Pt(1.5)
            tf = card.text_frame
            tf.word_wrap = True
            tf.margin_left = Inches(0.15)
            tf.margin_right = Inches(0.15)
            tf.margin_top = Inches(0.15)
            rn = tf.paragraphs[0].add_run()
            rn.text = f"0{st.get('step_number', idx + 1)}"
            rn.font.name = font_title
            rn.font.size = Pt(22)
            rn.font.bold = True
            rn.font.color.rgb = accent
            pt = tf.add_paragraph()
            rt = pt.add_run()
            rt.text = str(st.get("title", ""))
            rt.font.name = font_title
            rt.font.size = Pt(17)
            rt.font.bold = True
            rt.font.color.rgb = secondary
            pd = tf.add_paragraph()
            pd.space_before = Pt(6)
            rd = pd.add_run()
            rd.text = str(st.get("description", ""))
            rd.font.name = font_body
            rd.font.size = Pt(14)
            rd.font.color.rgb = body_rgb
        if slide_img:
            place_picture(slide, slide_img, Inches(8.95), Inches(1.90), Inches(3.75), Inches(4.2), blog_url)
    elif style in ("sidebar_accent", "geometric_bold"):
        # Horizontal stacked step rows with circular numbered badges
        row_w = 7.9 if slide_img else 12.0
        for idx, st in enumerate(steps):
            ry = Inches(1.85 + idx * 1.18)
            circ = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(lm), ry + Inches(0.12), Inches(0.75), Inches(0.75))
            circ.fill.solid()
            circ.fill.fore_color.rgb = accent if idx % 2 else primary
            circ.line.fill.background()
            cp = circ.text_frame.paragraphs[0]
            cp.alignment = PP_ALIGN.CENTER
            cr = cp.add_run()
            cr.text = str(st.get("step_number", idx + 1))
            cr.font.name = font_title
            cr.font.size = Pt(20)
            cr.font.bold = True
            cr.font.color.rgb = RGBColor(255, 255, 255)

            card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(lm + 0.95), ry, Inches(row_w - 0.95), Inches(1.0))
            card.fill.solid()
            card.fill.fore_color.rgb = card_bg
            card.line.color.rgb = tpl["card_border"]
            card.line.width = Pt(1.2)
            tf = card.text_frame
            tf.word_wrap = True
            tf.margin_left = Inches(0.18)
            tf.margin_top = Inches(0.08)
            rt = tf.paragraphs[0].add_run()
            rt.text = str(st.get("title", ""))
            rt.font.name = font_title
            rt.font.size = Pt(16)
            rt.font.bold = True
            rt.font.color.rgb = secondary
            pd = tf.add_paragraph()
            rd = pd.add_run()
            rd.text = str(st.get("description", ""))
            rd.font.name = font_body
            rd.font.size = Pt(13)
            rd.font.color.rgb = body_rgb
        if slide_img:
            place_picture(slide, slide_img, Inches(8.9), Inches(1.85), Inches(3.8), Inches(4.4), blog_url)
    else:
        total_w = 8.0 if slide_img else 12.0
        n = len(steps)
        arrow_w = 0.32
        step_w = (total_w - arrow_w * max(0, n - 1)) / max(1, n)
        for idx, st in enumerate(steps):
            lx = Inches(lm + idx * (step_w + arrow_w))
            box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, lx, Inches(2.05), Inches(step_w), Inches(3.95))
            box.fill.solid()
            box.fill.fore_color.rgb = card_bg
            box.line.color.rgb = accent if idx % 2 else primary
            box.line.width = Pt(1.5)
            tf = box.text_frame
            tf.word_wrap = True
            tf.margin_left = Inches(0.15)
            tf.margin_right = Inches(0.15)
            tf.margin_top = Inches(0.18)
            rn = tf.paragraphs[0].add_run()
            rn.text = f"STEP {st.get('step_number', idx + 1)}"
            rn.font.name = font_body
            rn.font.size = Pt(14)
            rn.font.bold = True
            rn.font.color.rgb = primary
            pt = tf.add_paragraph()
            pt.space_before = Pt(6)
            rt = pt.add_run()
            rt.text = str(st.get("title", ""))
            rt.font.name = font_title
            rt.font.size = Pt(17)
            rt.font.bold = True
            rt.font.color.rgb = secondary
            pd = tf.add_paragraph()
            pd.space_before = Pt(6)
            rd = pd.add_run()
            rd.text = str(st.get("description", ""))
            rd.font.name = font_body
            rd.font.size = Pt(14)
            rd.font.color.rgb = body_rgb
            if idx < n - 1:
                arr = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(lm + idx * (step_w + arrow_w) + step_w + 0.04), Inches(3.8), Inches(arrow_w - 0.08), Inches(0.38))
                arr.fill.solid()
                arr.fill.fore_color.rgb = primary
                arr.line.fill.background()
        if slide_img:
            place_picture(slide, slide_img, Inches(8.95), Inches(2.05), Inches(3.75), Inches(4.1), blog_url)

    add_hyperlink_line(slide, Inches(lm), Inches(6.88), Inches(12.0), Inches(0.38), "Website", website_url, primary, 11, label_rgb=body_rgb, font_name=font_body)


def render_slide_4(
    slide,
    tpl: dict[str, Any],
    s4_data: dict[str, Any],
    *,
    project_name: str,
    website_url: str,
    blog_url: str,
    logo_path: Optional[Path],
    slide_img: Optional[Path],
) -> None:
    lm = add_slide_chrome(slide, tpl, project_name, logo_path, is_hero=False, slide_num=4)
    style = tpl["layout_style"]
    font_title, font_body = tpl["font_title"], tpl["font_body"]
    primary, secondary, accent = tpl["primary"], tpl["secondary"], tpl["accent"]
    card_bg, body_rgb = tpl["card_bg"], tpl["text_body"]

    hb = slide.shapes.add_textbox(Inches(lm), Inches(1.05), Inches(12.0), Inches(0.65))
    rh = hb.text_frame.paragraphs[0].add_run()
    rh.text = str(s4_data.get("heading", "Key Benefits & Takeaways"))
    rh.font.name = font_title
    rh.font.size = Pt(28)
    rh.font.bold = True
    rh.font.color.rgb = secondary

    points = (s4_data.get("points") or [])[:4] or [{"title": "Practical Value", "description": "Actionable benefits for readers."}]

    if style in ("dark_modern", "geometric_bold"):
        bar_w = 7.7 if slide_img else 12.0
        for idx, pt_item in enumerate(points):
            cy = Inches(1.85 + idx * 1.20)
            card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(lm), cy, Inches(bar_w), Inches(1.05))
            card.fill.solid()
            card.fill.fore_color.rgb = card_bg
            card.line.color.rgb = tpl["card_border"]
            card.line.width = Pt(1.2)
            pct = 0.92 - idx * 0.12
            prog = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(lm + 0.18), cy + Inches(0.88), Inches((bar_w - 0.36) * pct), Inches(0.08))
            prog.fill.solid()
            prog.fill.fore_color.rgb = accent if idx % 2 else primary
            prog.line.fill.background()
            tf = card.text_frame
            tf.word_wrap = True
            tf.margin_left = Inches(0.18)
            tf.margin_top = Inches(0.08)
            rt = tf.paragraphs[0].add_run()
            rt.text = f"{idx + 1}. {pt_item.get('title', '')}"
            rt.font.name = font_title
            rt.font.size = Pt(16)
            rt.font.bold = True
            rt.font.color.rgb = primary
            pd = tf.add_paragraph()
            rd = pd.add_run()
            rd.text = str(pt_item.get("description", ""))
            rd.font.name = font_body
            rd.font.size = Pt(13)
            rd.font.color.rgb = body_rgb
        if slide_img:
            place_picture(slide, slide_img, Inches(8.65), Inches(1.85), Inches(4.05), Inches(4.45), blog_url)
    elif style == "corporate_blue":
        t_w = Inches(7.7) if slide_img else Inches(12.0)
        rows = [[str(p.get("title", "")), str(p.get("description", ""))] for p in points]
        add_table_block(
            slide,
            ["Key Takeaway", "Impact"],
            rows,
            Inches(lm),
            Inches(1.85),
            t_w,
            Inches(4.4),
            header_bg=primary,
            row_bg=card_bg,
            alt_bg=tpl["bg_content"],
            text_rgb=body_rgb,
            font_name=font_body,
        )
        if slide_img:
            place_picture(slide, slide_img, Inches(8.65), Inches(1.85), Inches(4.05), Inches(4.4), blog_url)
    elif style in ("sidebar_accent", "magazine_split"):
        # Left image + right vertical checklist
        img_left = slide_img is not None
        list_x = Inches(5.1) if img_left else Inches(lm)
        list_w = Inches(7.6) if img_left else Inches(12.0)
        for idx, pt_item in enumerate(points):
            ry = Inches(1.85 + idx * 1.18)
            card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, list_x, ry, list_w, Inches(1.04))
            card.fill.solid()
            card.fill.fore_color.rgb = card_bg
            card.line.color.rgb = accent if idx % 2 else primary
            card.line.width = Pt(1.2)
            tf = card.text_frame
            tf.word_wrap = True
            tf.margin_left = Inches(0.18)
            tf.margin_top = Inches(0.08)
            rt = tf.paragraphs[0].add_run()
            rt.text = f"✓  {pt_item.get('title', '')}"
            rt.font.name = font_title
            rt.font.size = Pt(16)
            rt.font.bold = True
            rt.font.color.rgb = primary
            pd = tf.add_paragraph()
            rd = pd.add_run()
            rd.text = str(pt_item.get("description", ""))
            rd.font.name = font_body
            rd.font.size = Pt(13)
            rd.font.color.rgb = body_rgb
        if slide_img:
            place_picture(slide, slide_img, Inches(lm), Inches(1.85), Inches(4.2), Inches(4.4), blog_url)
    else:
        img_left = style == "warm_craft" and slide_img is not None
        grid_x = 4.95 if img_left else lm
        grid_w = 7.75 if img_left else (8.05 if slide_img else 12.0)
        col_w = (grid_w - 0.3) / 2
        for idx, pt_item in enumerate(points):
            col, row = idx % 2, idx // 2
            cx = Inches(grid_x + col * (col_w + 0.3))
            cy = Inches(1.90 + row * 2.25)
            shape_t = MSO_SHAPE.RECTANGLE if style == "minimal_swiss" else MSO_SHAPE.ROUNDED_RECTANGLE
            card = slide.shapes.add_shape(shape_t, cx, cy, Inches(col_w), Inches(2.0))
            card.fill.solid()
            card.fill.fore_color.rgb = card_bg
            card.line.color.rgb = primary
            card.line.width = Pt(1.2)
            tf = card.text_frame
            tf.word_wrap = True
            tf.margin_left = Inches(0.18)
            tf.margin_right = Inches(0.15)
            tf.margin_top = Inches(0.14)
            rt = tf.paragraphs[0].add_run()
            rt.text = f"0{idx + 1}  {pt_item.get('title', '')}"
            rt.font.name = font_title
            rt.font.size = Pt(16)
            rt.font.bold = True
            rt.font.color.rgb = secondary
            pd = tf.add_paragraph()
            pd.space_before = Pt(6)
            rd = pd.add_run()
            rd.text = str(pt_item.get("description", ""))
            rd.font.name = font_body
            rd.font.size = Pt(14)
            rd.font.color.rgb = body_rgb
        if slide_img:
            ix = Inches(lm) if img_left else Inches(8.95)
            place_picture(slide, slide_img, ix, Inches(1.90), Inches(3.8), Inches(4.2), blog_url)

    add_hyperlink_line(slide, Inches(lm), Inches(6.88), Inches(12.0), Inches(0.38), "Website", website_url, primary, 11, label_rgb=body_rgb, font_name=font_body)


def render_slide_5(
    slide,
    tpl: dict[str, Any],
    s5_data: dict[str, Any],
    *,
    project_name: str,
    website_url: str,
    blog_url: str,
    logo_path: Optional[Path],
) -> None:
    lm = add_slide_chrome(slide, tpl, project_name, logo_path, is_hero=True, slide_num=5)
    style = tpl["layout_style"]
    font_title, font_body = tpl["font_title"], tpl["font_body"]
    hero_text, hero_muted = tpl["text_hero"], tpl["text_hero_muted"]
    primary, accent = tpl["primary"], tpl["accent"]

    heading_txt = str(s5_data.get("heading", "Conclusion & Next Steps"))
    msg_txt = str(s5_data.get("closing_message", ""))
    cta_txt = str(s5_data.get("cta_text", ""))

    if style in ("dark_modern", "sidebar_accent", "minimal_swiss"):
        # Split 50/50 CTA: left heading + message, right vertical CTA block
        hb = slide.shapes.add_textbox(Inches(lm), Inches(1.40), Inches(5.8), Inches(1.2))
        hb.text_frame.word_wrap = True
        rh = hb.text_frame.paragraphs[0].add_run()
        rh.text = heading_txt
        rh.font.name = font_title
        rh.font.size = Pt(32)
        rh.font.bold = True
        rh.font.color.rgb = hero_text

        mb = slide.shapes.add_textbox(Inches(lm), Inches(2.75), Inches(5.8), Inches(2.1))
        mb.text_frame.word_wrap = True
        rm = mb.text_frame.paragraphs[0].add_run()
        rm.text = msg_txt
        rm.font.name = font_body
        rm.font.size = Pt(19)
        rm.font.color.rgb = hero_muted

        shape_t = MSO_SHAPE.RECTANGLE if style == "minimal_swiss" else MSO_SHAPE.ROUNDED_RECTANGLE
        cta = slide.shapes.add_shape(shape_t, Inches(6.9), Inches(1.50), Inches(5.8), Inches(3.4))
        cta.fill.solid()
        cta.fill.fore_color.rgb = primary
        cta.line.fill.background()
        cta.text_frame.word_wrap = True
        cta.text_frame.margin_left = Inches(0.3)
        cta.text_frame.margin_right = Inches(0.3)
        p_cta = cta.text_frame.paragraphs[0]
        p_cta.alignment = PP_ALIGN.CENTER
        r_cta = p_cta.add_run()
        r_cta.text = cta_txt
        r_cta.font.name = font_title
        r_cta.font.size = Pt(24)
        r_cta.font.bold = True
        r_cta.font.color.rgb = RGBColor(255, 255, 255)
    elif style in ("centered_editorial", "corporate_blue"):
        # Centered framed card
        frame = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(1.2), Inches(1.30), Inches(10.93), Inches(3.9))
        frame.fill.solid()
        frame.fill.fore_color.rgb = tpl["card_bg"]
        frame.line.color.rgb = primary
        frame.line.width = Pt(2)

        hb = slide.shapes.add_textbox(Inches(1.6), Inches(1.55), Inches(10.1), Inches(0.85))
        p_h = hb.text_frame.paragraphs[0]
        p_h.alignment = PP_ALIGN.CENTER
        rh = p_h.add_run()
        rh.text = heading_txt
        rh.font.name = font_title
        rh.font.size = Pt(30)
        rh.font.bold = True
        rh.font.color.rgb = tpl["secondary"]

        mb = slide.shapes.add_textbox(Inches(1.6), Inches(2.45), Inches(10.1), Inches(1.1))
        mb.text_frame.word_wrap = True
        p_m = mb.text_frame.paragraphs[0]
        p_m.alignment = PP_ALIGN.CENTER
        rm = p_m.add_run()
        rm.text = msg_txt
        rm.font.name = font_body
        rm.font.size = Pt(18)
        rm.font.color.rgb = tpl["text_body"]

        cta = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(2.2), Inches(3.75), Inches(8.9), Inches(1.05))
        cta.fill.solid()
        cta.fill.fore_color.rgb = primary
        cta.line.fill.background()
        p_cta = cta.text_frame.paragraphs[0]
        p_cta.alignment = PP_ALIGN.CENTER
        r_cta = p_cta.add_run()
        r_cta.text = cta_txt
        r_cta.font.name = font_title
        r_cta.font.size = Pt(20)
        r_cta.font.bold = True
        r_cta.font.color.rgb = RGBColor(255, 255, 255)
    else:
        hb = slide.shapes.add_textbox(Inches(lm), Inches(1.25), Inches(11.8), Inches(0.85))
        rh = hb.text_frame.paragraphs[0].add_run()
        rh.text = heading_txt
        rh.font.name = font_title
        rh.font.size = Pt(34)
        rh.font.bold = True
        rh.font.color.rgb = hero_text

        mb = slide.shapes.add_textbox(Inches(lm), Inches(2.20), Inches(11.8), Inches(1.3))
        mb.text_frame.word_wrap = True
        rm = mb.text_frame.paragraphs[0].add_run()
        rm.text = msg_txt
        rm.font.name = font_body
        rm.font.size = Pt(20)
        rm.font.color.rgb = hero_muted

        cta = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(lm), Inches(3.75), Inches(11.8), Inches(1.35))
        cta.fill.solid()
        cta.fill.fore_color.rgb = primary
        cta.line.fill.background()
        cta.text_frame.word_wrap = True
        p_cta = cta.text_frame.paragraphs[0]
        p_cta.alignment = PP_ALIGN.CENTER
        r_cta = p_cta.add_run()
        r_cta.text = cta_txt
        r_cta.font.name = font_title
        r_cta.font.size = Pt(22)
        r_cta.font.bold = True
        r_cta.font.color.rgb = RGBColor(255, 255, 255)

    link_rgb = accent if style not in ("minimal_swiss", "centered_editorial") else primary
    add_hyperlink_line(slide, Inches(lm), Inches(5.65), Inches(11.8), Inches(0.45), "Website", website_url, link_rgb, 15, label_rgb=hero_muted, font_name=font_body)
    add_hyperlink_line(slide, Inches(lm), Inches(6.20), Inches(11.8), Inches(0.45), "Source Blog", blog_url, link_rgb, 14, label_rgb=hero_muted, font_name=font_body)
