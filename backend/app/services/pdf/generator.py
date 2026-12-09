from __future__ import annotations

import re
from html import escape
from pathlib import Path
from typing import Optional

from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Flowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

from backend.app.schemas.schemas import StructuredArticle


class HyperlinkedImage(Flowable):
    """ReportLab Flowable that renders an image and attaches a clickable URI annotation to its bounds."""

    def __init__(self, image_path: Path, target_url: str, max_width: float = 7.0 * inch) -> None:
        super().__init__()
        self.image_path = image_path
        self.target_url = target_url
        with PILImage.open(image_path) as im:
            iw, ih = im.size
        aspect = ih / float(iw or 1)
        draw_w = min(max_width, 7.0 * inch)
        draw_h = draw_w * aspect
        if draw_h > 3.0 * inch:
            draw_h = 3.0 * inch
            draw_w = draw_h / float(aspect or 1)
        self.draw_width = draw_w
        self.draw_height = draw_h
        self.width = self.draw_width
        self.height = self.draw_height

    def draw(self) -> None:
        self.canv.drawImage(
            str(self.image_path),
            0,
            0,
            width=self.draw_width,
            height=self.draw_height,
            preserveAspectRatio=True,
            mask="auto",
        )
        if self.target_url:
            self.canv.linkURL(
                self.target_url,
                (0, 0, self.draw_width, self.draw_height),
                relative=1,
            )


def _body_with_contextual_links_html(
    text: str,
    internal_links: list[dict[str, str]],
    used_urls: set[str],
) -> str:
    stopwords = {"with", "from", "that", "this", "your", "about", "into", "what", "when", "where", "which", "their", "they", "have", "will", "more", "most", "some", "such", "than", "then", "also"}
    for item in internal_links:
        url = (item.get("url") or "").strip()
        label = (item.get("text") or "").strip()
        if not url or url in used_urls or len(label) < 4:
            continue
        candidates = [label]
        words = [w for w in re.findall(r"[A-Za-z]{4,}", label) if w.lower() not in stopwords]
        if len(words) >= 2:
            candidates.append(f"{words[0]} {words[1]}")
        slug_words = [w for w in re.findall(r"[A-Za-z]{5,}", url.rsplit("/", 1)[-1]) if w.lower() not in stopwords]
        for w in words + slug_words:
            if len(w) >= 5 and w not in candidates:
                candidates.append(w)
        for phrase in candidates:
            m = re.search(rf"\b{re.escape(phrase)}\b", text, re.IGNORECASE)
            if m:
                before = escape(text[: m.start()])
                matched = escape(text[m.start() : m.end()])
                after = escape(text[m.end() :])
                used_urls.add(url)
                return f'{before}<a href="{escape(url)}" color="#000000"><u>{matched}</u></a>{after}'
    return escape(text)


def _cta_html(cta_text: str, website_url: str) -> str:
    match = re.search(r"(visit our website|our website|website)", cta_text, re.IGNORECASE)
    if match and website_url:
        before = escape(cta_text[: match.start()])
        phrase = escape(cta_text[match.start() : match.end()])
        after = escape(cta_text[match.end() :])
        return f'{before}<a href="{escape(website_url)}" color="#000000"><u>{phrase}</u></a>{after}'
    return escape(cta_text)


def generate_article_pdf(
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
    """Convert the approved article into a clean black-and-white PDF matching the DOCX format."""
    del primary_color, secondary_color, logo_path
    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=LETTER,
        leftMargin=0.8 * inch,
        rightMargin=0.8 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title=article.seo_title or article.h1,
        author=project_name,
    )

    styles = getSampleStyleSheet()
    body_style = ParagraphStyle(
        "ArticleBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=11,
        leading=18.0,
        textColor=colors.black,
        spaceAfter=14,
    )
    seo_style = ParagraphStyle(
        "SeoTitle",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=20,
        leading=25,
        textColor=colors.black,
        spaceAfter=10,
    )
    h1_style = ParagraphStyle(
        "ArticleH1",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=24,
        textColor=colors.black,
        spaceBefore=10,
        spaceAfter=10,
    )
    h2_style = ParagraphStyle(
        "ArticleH2",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=16,
        leading=22,
        textColor=colors.black,
        spaceBefore=16,
        spaceAfter=8,
    )
    h3_style = ParagraphStyle(
        "ArticleH3",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=14,
        leading=20,
        textColor=colors.black,
        spaceBefore=12,
        spaceAfter=6,
    )

    story: list[Flowable] = []
    safe_web = escape(website_url)
    safe_blog = escape(blog_url)
    valid_images = [p for p in (image_paths or []) if p.exists()]

    # 1. SEO Title (Big & Highlighted Bold Black)
    story.append(Paragraph(escape(article.seo_title), seo_style))

    # 2. ONLY ONE IMAGE right above Meta Description (clickable to blog_url)
    if len(valid_images) >= 1:
        img1 = HyperlinkedImage(valid_images[0], blog_url)
        img1.hAlign = "CENTER"
        story.append(img1)
        story.append(Spacer(1, 8))

    # 3. Meta Description
    story.append(Paragraph(escape(article.meta_description), body_style))

    # 4. Website: <website_url>
    story.append(
        Paragraph(
            f'<b>Website:</b> <a href="{safe_web}" color="#000000"><u>{safe_web}</u></a>',
            body_style,
        )
    )

    # 5. H1 Main Title (Big & Bold Black)
    story.append(Paragraph(escape(article.h1), h1_style))

    used_inline_urls: set[str] = {website_url.rstrip("/"), blog_url.rstrip("/")}
    ctx_links = internal_links or []

    # 6. Introduction
    story.append(Paragraph(_body_with_contextual_links_html(article.introduction, ctx_links, used_inline_urls), body_style))

    clean_internal = [
        item for item in (internal_links or [])
        if item.get("url") and item["url"].rstrip("/") not in {website_url.rstrip("/"), blog_url.rstrip("/")}
    ][:4]

    # 7. Subheadings (smaller than title: H2 = 16pt, H3 = 14pt) + Middle CTA + Inline Internal Links
    mid_idx = max(1, len(article.sections) // 2)
    for idx, sec in enumerate(article.sections):
        story.append(Paragraph(escape(sec.heading), h2_style))
        if sec.body:
            story.append(Paragraph(_body_with_contextual_links_html(sec.body, ctx_links, used_inline_urls), body_style))
        for sub in sec.subsections:
            story.append(Paragraph(escape(sub.heading), h3_style))
            if sub.body:
                story.append(Paragraph(_body_with_contextual_links_html(sub.body, ctx_links, used_inline_urls), body_style))

        if idx < len(clean_internal):
            link_item = clean_internal[idx]
            norm_u = link_item["url"].rstrip("/")
            if norm_u not in used_inline_urls:
                used_inline_urls.add(norm_u)
                u = escape(link_item["url"])
                lbl = escape(link_item.get("text") or link_item["url"])
                story.append(Paragraph(f'<b>Related Reading:</b> <a href="{u}" color="#000000"><u>{lbl}</u></a>', body_style))

        if idx + 1 == mid_idx and article.middle_cta:
            story.append(Paragraph(_cta_html(article.middle_cta, website_url), body_style))

    # 8. FAQs
    if article.faqs:
        story.append(Paragraph("FAQs", h2_style))
        for faq in article.faqs:
            story.append(
                Paragraph(
                    f'<b>Q: {escape(faq.question)}</b> A: {escape(faq.answer)}',
                    body_style,
                )
            )

    # 9. Conclusion
    story.append(Paragraph("Conclusion", h2_style))
    story.append(Paragraph(escape(article.conclusion), body_style))

    # 10. Tags & Ending Blog URL (internal links are placed inline between related sections above)
    story.append(Paragraph(f'<b>Tags:</b> {escape(", ".join(article.tags))}', body_style))
    story.append(Paragraph(f'<b>Website:</b> <a href="{safe_blog}" color="#000000"><u>{safe_blog}</u></a>', body_style))

    doc.build(story)
    if not output_path.exists() or output_path.stat().st_size == 0:
        raise RuntimeError("Generated PDF file is missing or empty.")
    return output_path
