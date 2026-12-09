from __future__ import annotations

from pathlib import Path
from typing import Optional

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from backend.app.schemas.schemas import StructuredArticle


BLACK_RGB = RGBColor(0, 0, 0)


def add_hyperlink(
    paragraph,
    url: str,
    text: str,
    color_rgb: RGBColor = BLACK_RGB,
    bold: bool = False,
) -> None:
    """Insert a clickable external hyperlink into a python-docx paragraph using black text."""
    part = paragraph.part
    r_id = part.relate_to(url, RT.HYPERLINK, is_external=True)

    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)

    new_run = OxmlElement("w:r")
    rPr = OxmlElement("w:rPr")

    c = OxmlElement("w:color")
    c.set(qn("w:val"), f"{color_rgb[0]:02X}{color_rgb[1]:02X}{color_rgb[2]:02X}")
    rPr.append(c)

    u = OxmlElement("w:u")
    u.set(qn("w:val"), "single")
    rPr.append(u)

    if bold:
        b = OxmlElement("w:b")
        rPr.append(b)

    new_run.append(rPr)
    t = OxmlElement("w:t")
    t.text = text
    new_run.append(t)
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)


def _attach_hyperlink_to_inline_image(paragraph, run, target_url: str) -> None:
    """Attach an OOXML <a:hlinkClick> directly to an inserted inline image."""
    if not target_url:
        return
    r_id = paragraph.part.relate_to(target_url, RT.HYPERLINK, is_external=True)

    for doc_pr in run._r.xpath(".//wp:docPr"):
        existing = doc_pr.find(qn("a:hlinkClick"))
        if existing is not None:
            doc_pr.remove(existing)
        hlink = OxmlElement("a:hlinkClick")
        hlink.set(qn("r:id"), r_id)
        hlink.set("tooltip", target_url)
        doc_pr.insert(0, hlink)

    for c_nv_pr in run._r.xpath(".//pic:cNvPr"):
        existing = c_nv_pr.find(qn("a:hlinkClick"))
        if existing is not None:
            c_nv_pr.remove(existing)
        hlink = OxmlElement("a:hlinkClick")
        hlink.set(qn("r:id"), r_id)
        hlink.set("tooltip", target_url)
        c_nv_pr.insert(0, hlink)


def _insert_hyperlinked_image(
    doc: Document,
    image_path: Path,
    blog_url: str,
    max_width_inches: float = 7.0,
    max_height_inches: float = 3.0,
) -> None:
    """Add an image centered in the document with max_width=7.0" and max_height=3.0", hyperlinked to blog_url."""
    if not image_path.exists():
        return
    from PIL import Image as PILImage

    with PILImage.open(image_path) as im:
        iw, ih = im.size
    aspect = (ih / float(iw or 1))
    draw_w = max_width_inches
    draw_h = draw_w * aspect
    if draw_h > max_height_inches:
        draw_h = max_height_inches
        draw_w = draw_h / float(aspect or 1)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(8)
    run = p.add_run()
    run.add_picture(str(image_path), width=Inches(draw_w), height=Inches(draw_h))
    _attach_hyperlink_to_inline_image(p, run, blog_url)


def _add_paragraph_with_contextual_links(
    paragraph,
    text: str,
    internal_links: list[dict[str, str]],
    used_urls: set[str],
) -> None:
    """Render paragraph text in black, linking a contextually matching phrase if found."""
    import re

    stopwords = {"with", "from", "that", "this", "your", "about", "into", "what", "when", "where", "which", "their", "they", "have", "will", "more", "most", "some", "such", "than", "then", "also"}
    for item in internal_links:
        url = (item.get("url") or "").strip()
        label = (item.get("text") or "").strip()
        if not url or url in used_urls or len(label) < 4:
            continue
        # Try exact label match first, then significant multi-word or keyword match
        candidates = [label]
        words = [w for w in re.findall(r"[A-Za-z]{4,}", label) if w.lower() not in stopwords]
        if len(words) >= 2:
            candidates.append(f"{words[0]} {words[1]}")
        # Also match significant single keywords (>= 5 chars) from label or URL slug
        slug_words = [w for w in re.findall(r"[A-Za-z]{5,}", url.rsplit("/", 1)[-1]) if w.lower() not in stopwords]
        for w in words + slug_words:
            if len(w) >= 5 and w not in candidates:
                candidates.append(w)
        for phrase in candidates:
            m = re.search(rf"\b{re.escape(phrase)}\b", text, re.IGNORECASE)
            if m:
                before = text[: m.start()]
                matched = text[m.start() : m.end()]
                after = text[m.end() :]
                if before:
                    rb = paragraph.add_run(before)
                    rb.font.color.rgb = BLACK_RGB
                add_hyperlink(paragraph, url, matched, color_rgb=BLACK_RGB, bold=False)
                if after:
                    ra = paragraph.add_run(after)
                    ra.font.color.rgb = BLACK_RGB
                used_urls.add(url)
                return

    r = paragraph.add_run(text)
    r.font.color.rgb = BLACK_RGB


def _add_cta_with_internal_link(paragraph, cta_text: str, website_url: str) -> None:
    """Render CTA in black text, making 'Visit our website' / 'website' clickable if present."""
    import re

    match = re.search(r"(visit our website|our website|website)", cta_text, re.IGNORECASE)
    if match and website_url:
        before = cta_text[: match.start()]
        phrase = cta_text[match.start() : match.end()]
        after = cta_text[match.end() :]
        if before:
            r_b = paragraph.add_run(before)
            r_b.font.color.rgb = BLACK_RGB
        add_hyperlink(paragraph, website_url, phrase, color_rgb=BLACK_RGB, bold=False)
        if after:
            r_a = paragraph.add_run(after)
            r_a.font.color.rgb = BLACK_RGB
    else:
        r = paragraph.add_run(cta_text)
        r.font.color.rgb = BLACK_RGB


def generate_article_docx(
    article: StructuredArticle,
    output_path: Path,
    *,
    project_name: str,
    website_url: str,
    blog_url: str,
    primary_color: str = "#000000",
    secondary_color: str = "#000000",
    logo_path: Optional[Path] = None,
    image_paths: Optional[list[Path]] = None,
    internal_links: Optional[list[dict[str, str]]] = None,
) -> Path:
    """Generate black-and-white editable Word (.docx) with 1 top image above description, large bold title, smaller subheadings, and internal links."""
    del project_name, primary_color, secondary_color, logo_path
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = Document()

    for section in doc.sections:
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(0.9)
        section.right_margin = Inches(0.9)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(11.5)
    normal_style.font.color.rgb = BLACK_RGB
    normal_style.paragraph_format.line_spacing = 1.35
    normal_style.paragraph_format.space_after = Pt(14)

    for heading_style_name in ("Heading 1", "Heading 2", "Heading 3"):
        if heading_style_name in doc.styles:
            h_style = doc.styles[heading_style_name]
            h_style.font.name = "Calibri"
            h_style.font.color.rgb = BLACK_RGB

    valid_images = [p for p in (image_paths or []) if p.exists()]

    # 1. SEO Title (20pt Bold Black)
    p_seo = doc.add_paragraph()
    p_seo.paragraph_format.space_after = Pt(6)
    r_seo = p_seo.add_run(article.seo_title)
    r_seo.bold = True
    r_seo.font.size = Pt(20)
    r_seo.font.color.rgb = BLACK_RGB

    # 2. ONLY ONE IMAGE right above the Meta Description (clickable to blog_url)
    if len(valid_images) >= 1:
        _insert_hyperlinked_image(doc, valid_images[0], blog_url)

    # 3. Meta Description
    p_meta = doc.add_paragraph()
    p_meta.paragraph_format.space_after = Pt(4)
    r_meta = p_meta.add_run(article.meta_description)
    r_meta.font.size = Pt(11)
    r_meta.font.color.rgb = BLACK_RGB

    # 4. Website: <website_url>
    p_top_web = doc.add_paragraph()
    p_top_web.paragraph_format.space_after = Pt(6)
    rw_top = p_top_web.add_run("Website: ")
    rw_top.bold = True
    rw_top.font.color.rgb = BLACK_RGB
    add_hyperlink(p_top_web, website_url, website_url, color_rgb=BLACK_RGB, bold=False)

    # 5. H1 Main Title (18pt Bold Black)
    h1_p = doc.add_heading(level=1)
    h1_run = h1_p.add_run(article.h1)
    h1_run.font.size = Pt(18)
    h1_run.font.bold = True
    h1_run.font.color.rgb = BLACK_RGB

    used_inline_urls: set[str] = {website_url.rstrip("/"), blog_url.rstrip("/")}
    ctx_links = internal_links or []

    # 6. Introduction
    intro_p = doc.add_paragraph()
    intro_p.paragraph_format.space_after = Pt(14)
    _add_paragraph_with_contextual_links(intro_p, article.introduction, ctx_links, used_inline_urls)

    # Prepare clean internal links to weave in between related content sections
    clean_internal = [
        item for item in (internal_links or [])
        if item.get("url") and item["url"].rstrip("/") not in {website_url.rstrip("/"), blog_url.rstrip("/")}
    ][:4]

    # 7. Subheadings (smaller than title: H2 = 14pt bold, H3 = 12pt bold) + Middle CTA + Inline Internal Links
    mid_idx = max(1, len(article.sections) // 2)
    for idx, sec in enumerate(article.sections):
        h2_p = doc.add_heading(level=2)
        h2_p.paragraph_format.space_before = Pt(14)
        h2_p.paragraph_format.space_after = Pt(8)
        h2_run = h2_p.add_run(sec.heading)
        h2_run.font.size = Pt(18)
        h2_run.font.bold = True
        h2_run.font.color.rgb = BLACK_RGB

        if sec.body:
            p = doc.add_paragraph()
            p.paragraph_format.space_after = Pt(14)
            _add_paragraph_with_contextual_links(p, sec.body, ctx_links, used_inline_urls)

        for sub in sec.subsections:
            h3_p = doc.add_heading(level=3)
            h3_p.paragraph_format.space_before = Pt(12)
            h3_p.paragraph_format.space_after = Pt(6)
            h3_run = h3_p.add_run(sub.heading)
            h3_run.font.size = Pt(18)
            h3_run.font.bold = True
            h3_run.font.color.rgb = BLACK_RGB
            if sub.body:
                sp = doc.add_paragraph()
                sp.paragraph_format.space_after = Pt(14)
                _add_paragraph_with_contextual_links(sp, sub.body, ctx_links, used_inline_urls)

        if idx < len(clean_internal):
            link_item = clean_internal[idx]
            norm_u = link_item["url"].rstrip("/")
            if norm_u not in used_inline_urls:
                used_inline_urls.add(norm_u)
                lp = doc.add_paragraph()
                lp.paragraph_format.space_after = Pt(12)
                r_pre = lp.add_run("Related Reading: ")
                r_pre.bold = True
                r_pre.font.color.rgb = BLACK_RGB
                add_hyperlink(
                    lp,
                    link_item["url"],
                    link_item.get("text") or link_item["url"],
                    color_rgb=BLACK_RGB,
                    bold=False,
                )

        if idx + 1 == mid_idx and article.middle_cta:
            cp = doc.add_paragraph()
            cp.paragraph_format.space_before = Pt(8)
            cp.paragraph_format.space_after = Pt(14)
            _add_cta_with_internal_link(cp, article.middle_cta, website_url)

    # 8. FAQs (subheading smaller than title: 13pt)
    if article.faqs:
        faq_h2 = doc.add_heading(level=2)
        faq_h2.paragraph_format.space_before = Pt(14)
        faq_h2.paragraph_format.space_after = Pt(8)
        faq_r = faq_h2.add_run("FAQs")
        faq_r.font.size = Pt(18)
        faq_r.font.bold = True
        faq_r.font.color.rgb = BLACK_RGB

        for faq in article.faqs:
            fp = doc.add_paragraph()
            fp.paragraph_format.space_after = Pt(12)
            qr = fp.add_run(f"Q: {faq.question} ")
            qr.bold = True
            qr.font.color.rgb = BLACK_RGB
            ar = fp.add_run(f"A: {faq.answer}")
            ar.font.color.rgb = BLACK_RGB

    # 9. Conclusion (subheading 13pt)
    conc_h2 = doc.add_heading(level=2)
    conc_h2.paragraph_format.space_before = Pt(14)
    conc_h2.paragraph_format.space_after = Pt(8)
    conc_r = conc_h2.add_run("Conclusion")
    conc_r.font.size = Pt(18)
    conc_r.font.bold = True
    conc_r.font.color.rgb = BLACK_RGB

    conc_p = doc.add_paragraph()
    conc_p.paragraph_format.space_after = Pt(14)
    conc_body_r = conc_p.add_run(article.conclusion)
    conc_body_r.font.color.rgb = BLACK_RGB

    # 10. Tags & Ending Blog URL (internal links are placed inline between related sections above)
    p_tags = doc.add_paragraph()
    p_tags.paragraph_format.space_after = Pt(4)
    rt_lbl = p_tags.add_run("Tags: ")
    rt_lbl.bold = True
    rt_lbl.font.color.rgb = BLACK_RGB
    rt_val = p_tags.add_run(", ".join(article.tags))
    rt_val.font.color.rgb = BLACK_RGB

    p_end_url = doc.add_paragraph()
    p_end_url.paragraph_format.space_after = Pt(4)
    rw_end = p_end_url.add_run("Website: ")
    rw_end.bold = True
    rw_end.font.color.rgb = BLACK_RGB
    add_hyperlink(p_end_url, blog_url, blog_url, color_rgb=BLACK_RGB, bold=False)

    doc.save(str(output_path))
    if not output_path.exists() or output_path.stat().st_size == 0:
        raise RuntimeError("Generated DOCX file is missing or empty.")
    return output_path
