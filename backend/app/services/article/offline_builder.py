from __future__ import annotations

import html
import math
import re
from io import BytesIO
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urljoin

import httpx
from PIL import Image, ImageDraw

from backend.app.core.security import SecurityValidationError, validate_external_url
from backend.app.schemas.schemas import (
    ArticleFAQ,
    ArticleSection,
    StructuredArticle,
)
from backend.app.services.article.quality import count_article_body_words
from backend.app.services.image.generator import brand_image_with_logo_and_link


def _first_sentences(text: str, max_words: int = 55) -> str:
    clean = re.sub(r"\s+", " ", (text or "")).strip()
    if not clean:
        return ""
    words = clean.split()
    if len(words) <= max_words:
        return clean
    snippet = " ".join(words[:max_words])
    last_dot = max(snippet.rfind("."), snippet.rfind("!"), snippet.rfind("?"))
    if last_dot > len(snippet) // 2:
        return snippet[: last_dot + 1]
    return snippet.rstrip(",;:") + "."


def build_offline_article_draft(
    *,
    project_name: str,
    blog_title: str,
    blog_content: str,
    headings: list[str],
    primary_keyword: str,
    secondary_keywords: list[str],
    target_audience: str,
    cta_text: str,
) -> StructuredArticle:
    """Create a structured, editable article draft from extracted/manual content without AI."""
    kw = (primary_keyword or (blog_title.split()[0] if blog_title else "topic")).strip()
    topic = (blog_title or kw).strip()
    audience = (target_audience or "readers").strip()

    raw_seo = topic if kw.lower() in topic.lower() else f"{topic} — {kw.title()}"
    if len(raw_seo) > 60:
        seo_title = raw_seo[:60].rsplit(" ", 1)[0].strip(" -:|,") or raw_seo[:60].strip()
    else:
        seo_title = raw_seo.strip()

    paragraphs = [p.strip() for p in re.split(r"\n{2,}", blog_content or "") if len(p.strip()) >= 25]
    all_sentences = [
        re.sub(r"\s+", " ", s).strip()
        for s in re.split(r"(?<=[.!?])\s+", (blog_content or "").strip())
        if len(s.strip()) >= 20
    ]
    if not paragraphs and all_sentences:
        mid = max(1, len(all_sentences) // 2)
        paragraphs = [" ".join(all_sentences[:mid]), " ".join(all_sentences[mid:])]
        paragraphs = [p for p in paragraphs if p]

    first_para = paragraphs[0] if paragraphs else blog_content
    raw_meta = _first_sentences(first_para, 22)
    if kw.lower() not in raw_meta.lower():
        raw_meta = f"Explore {kw}: {raw_meta}"
    if len(raw_meta) > 160:
        meta_description = raw_meta[:157].rsplit(" ", 1)[0].strip(" ,;:") + "..."
    else:
        meta_description = raw_meta.strip()

    h1 = topic

    intro_src = " ".join(all_sentences[:2]) if len(all_sentences) >= 2 else _first_sentences(first_para, 50)
    introduction = (
        f"{intro_src} For {audience}, understanding {kw} makes it easier to move forward with clarity and confidence."
        if intro_src
        else f"{topic} breaks down practical ways {audience} can approach {kw} with clarity and confidence."
    ).strip()

    # Build up to 4 distinct H2 sections without repeating the same source sentences
    clean_headings = [h.strip() for h in headings if h.strip() and h.strip().lower() != topic.lower()]
    remaining_sentences = all_sentences[2:] if len(all_sentences) > 2 else []

    target_sections = min(4, max(3, len(clean_headings)))
    default_angles = [
        f"Understanding {kw.title()} in Context",
        f"How {kw.title()} Works in Practice",
        f"Key Considerations for {audience.title()}",
        f"Putting {topic} Into Action",
    ]
    section_fallbacks = [
        f"Looking closely at {kw} helps {audience} separate essential facts from guesswork and focus on what actually drives meaningful results.",
        f"A clear, step-by-step workflow turns {topic} into manageable daily actions that fit naturally into real routines.",
        f"Paying attention to quality, timing, and consistency prevents common setbacks when applying {kw}.",
        f"Reviewing progress regularly allows {audience} to refine their approach with {project_name} and keep improving over time.",
    ]

    chunk_size = max(1, len(remaining_sentences) // target_sections) if remaining_sentences else 0
    sections: list[ArticleSection] = []
    for i in range(target_sections):
        sec_heading = clean_headings[i] if i < len(clean_headings) else default_angles[i % len(default_angles)]
        if chunk_size > 0:
            start_i = i * chunk_size
            end_i = (i + 1) * chunk_size if i < target_sections - 1 else len(remaining_sentences)
            slice_txt = " ".join(remaining_sentences[start_i:end_i]).strip()
            sec_body = f"{slice_txt} {section_fallbacks[i % len(section_fallbacks)]}".strip() if slice_txt else section_fallbacks[i % len(section_fallbacks)]
        else:
            sec_body = section_fallbacks[i % len(section_fallbacks)]

        sections.append(ArticleSection(heading=sec_heading, body=sec_body, subsections=[]))

    middle_cta = cta_text.strip() or f"Visit our website and connect with our team to explore how {project_name} can help."

    # Build 5 distinct, non-repetitive FAQs grounded in the topic
    faqs: list[ArticleFAQ] = [
        ArticleFAQ(
            question=f"Why is {kw} important for {audience}?",
            answer=f"Focusing on {kw} gives {audience} a clearer framework for making informed decisions around {topic}.",
        ),
        ArticleFAQ(
            question=f"What is covered under {sections[0].heading}?",
            answer=_first_sentences(sections[0].body, 24) or f"It highlights the core principles behind {kw}.",
        ),
        ArticleFAQ(
            question=f"How can you apply {sections[1].heading if len(sections) > 1 else kw} effectively?",
            answer=f"Start with small, consistent steps and evaluate what works best for your goals with {kw}.",
        ),
        ArticleFAQ(
            question=f"What common mistake should {audience} avoid with {kw}?",
            answer="Avoid rushing into changes without reviewing your core goals and the practical details outlined in the guide.",
        ),
        ArticleFAQ(
            question=f"Where can {audience} get further support on {topic}?",
            answer=f"Visit {project_name} through the linked website to explore additional resources and next steps.",
        ),
    ]

    key_focus = ", ".join(s.heading for s in sections[:2]) or topic
    base_closing = _first_sentences(paragraphs[-1], 35) if len(paragraphs) >= 2 else ""
    conclusion = (
        f"{base_closing} Understanding {key_focus.lower()} helps {audience} make informed, practical choices around {kw}. "
        f"Start applying these steps steadily and connect with {project_name} whenever you need deeper guidance."
    ).strip()

    extra_tag_candidates = [
        kw,
        *[k.strip() for k in secondary_keywords if k.strip()],
        project_name,
        *[h[:40] for h in clean_headings[:4]],
        f"{kw} guide",
        f"{kw} tips",
        f"{kw} benefits",
        f"{kw} best practices",
        f"{kw} overview",
        f"{project_name} {kw}",
    ]
    tags = list(dict.fromkeys([t.strip() for t in extra_tag_candidates if t and t.strip()]))[:12]

    article = StructuredArticle(
        seo_title=seo_title,
        meta_description=meta_description,
        h1=h1,
        introduction=introduction,
        sections=sections,
        middle_cta=middle_cta,
        faqs=faqs[:5],
        conclusion=conclusion,
        tags=tags,
    )

    # Ensure offline article body is always above 300 words (target >= 320 words)
    expansions = [
        f"Taking a steady, practical approach to {kw} makes it much easier for {audience} to see real improvements without feeling overwhelmed.",
        f"When people focus on clear everyday habits around {topic}, they build stronger results that hold up over time.",
        f"Teams and individuals working with {project_name} often start by reviewing what already works well and refining one small step at a time.",
        f"By keeping decisions simple, transparent, and grounded in real needs, {audience} can get lasting value from {kw}.",
    ]
    exp_idx = 0
    while count_article_body_words(article) < 320 and exp_idx < len(expansions):
        sec_idx = exp_idx % len(article.sections)
        article.sections[sec_idx].body = f"{article.sections[sec_idx].body.rstrip()} {expansions[exp_idx]}".strip()
        exp_idx += 1

    if count_article_body_words(article) < 320:
        article.conclusion = (
            f"{article.conclusion.rstrip()} Exploring {topic} step by step gives {audience} a clear, reliable path forward with {project_name}."
        ).strip()

    return article


def build_offline_ppt_structure(article: StructuredArticle, fallback_cta: str = "") -> dict[str, Any]:
    """Derive a clean 5-slide presentation outline directly from the approved article without AI."""
    sec_cards = []
    for sec in article.sections[:4]:
        sec_cards.append({"title": sec.heading[:48], "description": _first_sentences(sec.body, 18)})
    while len(sec_cards) < 3:
        idx = len(sec_cards) + 1
        sec_cards.append({"title": f"Key Point {idx}", "description": _first_sentences(article.introduction, 18)})

    steps = []
    for idx, sec in enumerate(article.sections[:3], start=1):
        steps.append({"step_number": idx, "title": sec.heading[:32], "description": _first_sentences(sec.body, 15)})
    if len(steps) < 3:
        steps.append({"step_number": len(steps) + 1, "title": "Take Action", "description": _first_sentences(article.conclusion, 15)})

    points = []
    for faq in article.faqs[:4]:
        points.append({"title": faq.question[:42], "description": _first_sentences(faq.answer, 16)})

    return {
        "slide_1": {
            "title": article.h1[:80],
            "subtitle": _first_sentences(article.meta_description or article.introduction, 20),
        },
        "slide_2": {
            "heading": "Key Information",
            "sections": sec_cards,
        },
        "slide_3": {
            "heading": "Core Process & Breakdown",
            "steps": steps,
        },
        "slide_4": {
            "heading": "Key Questions & Takeaways",
            "points": points or sec_cards,
        },
        "slide_5": {
            "heading": "Conclusion & Next Steps",
            "closing_message": _first_sentences(article.conclusion, 28),
            "cta_text": article.middle_cta or fallback_cta or "Visit our website to learn more.",
        },
    }


def _hex_to_rgb(hex_color: str, fallback: tuple[int, int, int]) -> tuple[int, int, int]:
    clean = (hex_color or "").lstrip("#")
    if len(clean) == 6:
        try:
            return tuple(int(clean[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
        except ValueError:
            pass
    return fallback


def _create_brand_abstract_visual(
    out_path: Path,
    variant_index: int,
    primary_color: str,
    secondary_color: str,
    accent_color: str,
) -> None:
    """Create a clean, text-free, watermark-free geometric editorial visual in brand colors."""
    w, h = 1024, 640
    p_rgb = _hex_to_rgb(primary_color, (37, 99, 235))
    s_rgb = _hex_to_rgb(secondary_color, (15, 23, 42))
    a_rgb = _hex_to_rgb(accent_color, (16, 185, 129))

    img = Image.new("RGB", (w, h), (248, 250, 252))
    draw = ImageDraw.Draw(img)

    # Smooth subtle gradient background
    for y in range(h):
        t = y / float(h)
        r = int((1 - t) * 244 + t * (p_rgb[0] * 0.18 + 210))
        g = int((1 - t) * 247 + t * (p_rgb[1] * 0.18 + 210))
        b = int((1 - t) * 252 + t * (p_rgb[2] * 0.18 + 215))
        draw.line([(0, y), (w, y)], fill=(min(255, r), min(255, g), min(255, b)))

    # Distinct clean geometric composition per index (strictly NO text or logos)
    shift = (variant_index * 140) % 360
    cx = 260 + (variant_index * 210) % 520
    cy = 240 + (variant_index * 90) % 180

    draw.ellipse([cx - 220, cy - 220, cx + 220, cy + 220], fill=p_rgb)
    draw.ellipse([cx + 40, cy - 110, cx + 320, cy + 170], fill=a_rgb)
    draw.rounded_rectangle([90 + shift // 2, 360, 460 + shift // 2, 540], radius=32, fill=s_rgb)

    # Subtle layered wave dots
    for i in range(6):
        dx = 120 + i * 140
        dy = int(140 + 45 * math.sin(i + variant_index))
        draw.ellipse([dx - 16, dy - 16, dx + 16, dy + 16], fill=a_rgb if i % 2 else p_rgb)

    img.save(out_path, format="PNG")


def prepare_offline_images(
    images_dir: Path,
    *,
    source_image_urls: list[dict[str, str]],
    image_count: int = 3,
    topic: str = "Editorial visual",
    blog_url: str = "",
    website_url: str = "",
    logo_path: Optional[Path] = None,
    primary_color: str = "#2563EB",
    secondary_color: str = "#0F172A",
    accent_color: str = "#10B981",
) -> list[dict[str, Any]]:
    """Download actual blog images safely first, filling remaining slots with clean text-free brand visuals."""
    images_dir.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []

    candidate_urls = [str(item.get("url", "")).strip() for item in source_image_urls if item.get("url")]

    # If blog source didn't yield enough images (e.g. manual entry or sparse page), extract from website_url / blog_url
    if len(candidate_urls) < image_count:
        from bs4 import BeautifulSoup

        for fallback_page in [u for u in (blog_url, website_url) if u and u.startswith("http")]:
            if len(candidate_urls) >= image_count * 2:
                break
            try:
                safe_page = validate_external_url(fallback_page, resolve_dns=True)
                with httpx.Client(timeout=12.0, follow_redirects=True, http2=False) as client:
                    resp = client.get(safe_page, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36"})
                if resp.status_code == 200 and "html" in resp.headers.get("content-type", "").lower():
                    soup = BeautifulSoup(resp.text, "lxml")
                    for m_prop in ("og:image", "twitter:image"):
                        mt = soup.find("meta", property=m_prop) or soup.find("meta", attrs={"name": m_prop})
                        if mt and mt.get("content"):
                            u = urljoin(safe_page, str(mt["content"]).strip())
                            if u not in candidate_urls:
                                candidate_urls.append(u)
                    for img_tag in soup.find_all("img"):
                        raw_src = str(img_tag.get("data-src") or img_tag.get("data-lazy-src") or img_tag.get("data-original") or img_tag.get("src") or "").strip()
                        if not raw_src or raw_src.startswith("data:"):
                            continue
                        u = urljoin(safe_page, raw_src)
                        if any(skip in u.lower() for skip in ("icon", "sprite", "pixel", "avatar", "logo", "1x1")):
                            continue
                        if u not in candidate_urls:
                            candidate_urls.append(u)
            except Exception:
                continue

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
        "Accept": "image/png,image/jpeg,image/webp,image/*,*/*;q=0.8",
    }
    if blog_url:
        headers["Referer"] = blog_url

    for raw_url in candidate_urls:
        if len(results) >= image_count:
            break
        idx = len(results) + 1
        file_name = f"Image_{idx:02d}.png"
        file_path = images_dir / file_name
        try:
            safe_url = validate_external_url(raw_url, resolve_dns=True)
            with httpx.Client(timeout=12.0, follow_redirects=False, headers=headers) as client:
                resp = client.get(safe_url)
                if resp.status_code in {301, 302, 303, 307, 308} and resp.headers.get("location"):
                    redir = validate_external_url(urljoin(safe_url, resp.headers["location"]), resolve_dns=True)
                    resp = client.get(redir)
                if resp.status_code == 200 and len(resp.content) <= 10 * 1024 * 1024:
                    with Image.open(BytesIO(resp.content)) as pil_img:
                        if pil_img.width >= 80 and pil_img.height >= 60:
                            if pil_img.mode not in ("RGB", "RGBA"):
                                pil_img = pil_img.convert("RGB")
                            pil_img = brand_image_with_logo_and_link(
                                pil_img,
                                logo_path=logo_path,
                                website_url=website_url or blog_url,
                                primary_color=primary_color,
                            )
                            pil_img.save(file_path, format="PNG")
                            results.append(
                                {
                                    "image_index": idx,
                                    "file_name": file_name,
                                    "file_path": str(file_path),
                                    "prompt_used": f"Blog source image: {safe_url}",
                                    "alt_text": f"{topic} visual {idx}",
                                    "status": "completed",
                                    "error_message": "",
                                }
                            )
        except (SecurityValidationError, Exception):
            continue

    # Only create 1 clean fallback editorial visual if NO blog images could be downloaded
    if not results:
        file_name = "Image_01.png"
        file_path = images_dir / file_name
        _create_brand_abstract_visual(file_path, 1, primary_color, secondary_color, accent_color)
        with Image.open(file_path) as fallback_img:
            branded = brand_image_with_logo_and_link(
                fallback_img,
                logo_path=logo_path,
                website_url=website_url or blog_url,
                primary_color=primary_color,
            )
            branded.save(file_path, format="PNG")
        results.append(
            {
                "image_index": 1,
                "file_name": file_name,
                "file_path": str(file_path),
                "prompt_used": "Editorial brand-color visual (no AI)",
                "alt_text": f"{topic} visual 1",
                "status": "completed",
                "error_message": "",
            }
        )

    # Write separate text file and clickable HTML file with corresponding source & website links
    links_file = images_dir / "image_links.txt"
    link_lines = [
        f"Website URL: {website_url}" if website_url else "Website URL: N/A",
        f"Blog URL: {blog_url}" if blog_url else "Blog URL: N/A",
        "",
    ]
    html_items: list[str] = []
    for item in results:
        prompt_info = item.get("prompt_used", "")
        src_url = prompt_info.replace("Blog source image: ", "") if prompt_info.startswith("Blog source image: ") else ""
        link_lines.append(f"{item['file_name']}")
        link_lines.append(f"Image Source URL: {src_url or 'Generated fallback visual (no external image URL)'}")
        if website_url:
            link_lines.append(f"Website Link: {website_url}")
        if blog_url:
            link_lines.append(f"Blog Link: {blog_url}")
        link_lines.append("")

        fname_esc = html.escape(item["file_name"])
        src_html = (
            f'<a href="{html.escape(src_url)}" target="_blank">{html.escape(src_url)}</a>'
            if src_url
            else "Generated fallback visual"
        )
        web_html = (
            f'<a href="{html.escape(website_url)}" target="_blank">{html.escape(website_url)}</a>'
            if website_url
            else "N/A"
        )
        blog_html = (
            f'<a href="{html.escape(blog_url)}" target="_blank">{html.escape(blog_url)}</a>'
            if blog_url
            else "N/A"
        )
        html_items.append(
            f"<li><strong>{fname_esc}</strong><br>"
            f"Image Source: {src_html}<br>"
            f"Website Link: {web_html}<br>"
            f"Blog Link: {blog_html}</li>"
        )

    links_file.write_text("\n".join(link_lines).strip() + "\n", encoding="utf-8")
    (images_dir / "image_links.html").write_text(
        "<!doctype html><html><head><meta charset='utf-8'><title>Image Links</title></head>"
        "<body><h2>Image Clickable Links</h2><ul>" + "".join(html_items) + "</ul></body></html>",
        encoding="utf-8",
    )

    return results
