from __future__ import annotations

import re
from collections import Counter
from typing import Any
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup, Tag

from backend.app.core.security import SecurityValidationError, validate_external_url


STOPWORDS = {
    "the", "and", "for", "that", "with", "this", "from", "your", "have", "more",
    "about", "will", "into", "what", "when", "where", "which", "their", "they",
    "them", "been", "being", "also", "some", "such", "than", "then", "these",
    "those", "very", "just", "like", "make", "made", "most", "many", "much",
    "only", "over", "each", "other", "well", "can", "could", "would", "should",
    "there", "here", "does", "done", "how", "why", "who", "are", "was", "were",
    "has", "had", "not", "but", "all", "any", "our", "out", "you", "its",
}

MAX_HTML_BYTES = 5 * 1024 * 1024  # 5 MB


class BlogExtractionError(Exception):
    """Raised when a blog URL cannot be safely fetched or parsed."""


async def _fetch_html_safely(url: str, max_redirects: int = 5) -> tuple[str, str]:
    """Fetch HTML while validating every redirect hop against SSRF rules."""
    current_url = validate_external_url(url, resolve_dns=True)
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }

    timeout = httpx.Timeout(30.0, connect=15.0)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=False, http2=False) as client:
        for _ in range(max_redirects + 1):
            try:
                resp = await client.get(current_url, headers=headers)
            except httpx.TimeoutException:
                resp = await client.get(current_url, headers=headers)
            if resp.status_code in {301, 302, 303, 307, 308}:
                location = resp.headers.get("location")
                if not location:
                    raise BlogExtractionError("Received redirect response without a Location header.")
                next_url = urljoin(current_url, location)
                current_url = validate_external_url(next_url, resolve_dns=True)
                continue

            if resp.status_code >= 400:
                raise BlogExtractionError(
                    f"Target webpage returned HTTP {resp.status_code}. You can use Manual Content Entry instead."
                )

            content_type = resp.headers.get("content-type", "").lower()
            if "text/html" not in content_type and "application/xhtml" not in content_type:
                raise BlogExtractionError(
                    f"Unsupported content type '{content_type or 'unknown'}'. Expected an HTML webpage."
                )

            if len(resp.content) > MAX_HTML_BYTES:
                raise BlogExtractionError("Webpage exceeds the 5 MB extraction limit.")

            return resp.text, current_url

    raise BlogExtractionError("Too many redirects while fetching the blog URL.")


def _extract_keywords_from_text(title: str, headings: list[str], body: str, meta_keywords: str) -> list[str]:
    """Derive relevant keywords strictly from terms present in the blog content."""
    keywords: list[str] = []
    content_lower = f"{title} {' '.join(headings)} {body}".lower()
    if meta_keywords:
        for item in meta_keywords.split(","):
            clean = item.strip()
            if clean and clean.lower() in content_lower and clean.lower() not in {k.lower() for k in keywords}:
                keywords.append(clean)

    weighted_text = f"{title} {title} {' '.join(headings)} {body[:4000]}"
    tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9\-]{2,}", weighted_text.lower())
    filtered = [t for t in tokens if t not in STOPWORDS and len(t) > 3]
    counts = Counter(filtered)

    # Also compute common 2-word phrases from title + headings + intro
    phrase_tokens = re.findall(r"[a-zA-Z][a-zA-Z0-9\-]{2,}", f"{title} {' '.join(headings)} {body[:1800]}".lower())
    bigrams: Counter[str] = Counter()
    for i in range(len(phrase_tokens) - 1):
        w1, w2 = phrase_tokens[i], phrase_tokens[i + 1]
        if w1 not in STOPWORDS and w2 not in STOPWORDS:
            bigrams[f"{w1} {w2}"] += 1

    for phrase, count in bigrams.most_common(6):
        if count >= 2 and phrase not in {k.lower() for k in keywords}:
            keywords.append(phrase)

    for word, _ in counts.most_common(10):
        if word not in {k.lower() for k in keywords}:
            keywords.append(word)
        if len(keywords) >= 8:
            break

    return keywords[:8]


def _select_main_container(soup: BeautifulSoup) -> Tag:
    """Pick the most likely main article container after stripping boilerplate."""
    for selector in [
        "nav", "footer", "header", "aside", "script", "style", "noscript",
        "form", "iframe", "svg", ".advertisement", ".ads", ".ad-banner",
        ".cookie-banner", ".sidebar", ".nav", ".menu", "#comments", ".comments",
    ]:
        for el in soup.select(selector):
            el.decompose()

    for candidate in ("article", "main", "[role='main']", ".post-content", ".entry-content", ".blog-content"):
        found = soup.select_one(candidate)
        if found and len(found.get_text(" ", strip=True)) > 180:
            return found

    # Fallback: pick div/section with largest paragraph text
    best_tag: Tag = soup.body or soup
    best_score = 0
    for tag in soup.find_all(["div", "section"]):
        p_text = " ".join(p.get_text(" ", strip=True) for p in tag.find_all("p", recursive=True))
        if len(p_text) > best_score:
            best_score = len(p_text)
            best_tag = tag
    return best_tag


def _normalize_image_url(raw_url: str) -> str:
    """Upgrade known CDN thumbnail/placeholder transforms (e.g. Wix /v1/fill/) to full-res URLs."""
    url = raw_url.strip()
    if "static.wixstatic.com/media/" in url and "/v1/" in url:
        return url.split("/v1/", 1)[0]
    return url


def _pick_best_srcset_url(srcset: str) -> str:
    best_url = ""
    best_w = -1
    for part in (srcset or "").split(","):
        tokens = part.strip().split()
        if not tokens:
            continue
        candidate = tokens[0]
        w = 0
        if len(tokens) > 1 and tokens[1].endswith("w"):
            try:
                w = int(tokens[1][:-1])
            except ValueError:
                w = 0
        if w > best_w or not best_url:
            best_w = w
            best_url = candidate
    return best_url


def parse_blog_html(html: str, source_url: str) -> dict[str, Any]:
    """Parse HTML content into structured blog extraction fields without fabricating missing data."""
    try:
        soup = BeautifulSoup(html, "lxml")
    except Exception:
        soup = BeautifulSoup(html, "html.parser")

    canonical_tag = soup.find("link", rel=lambda r: r and "canonical" in str(r).lower())
    canonical_url = ""
    if canonical_tag and canonical_tag.get("href"):
        canonical_url = urljoin(source_url, str(canonical_tag["href"]).strip())

    og_title = soup.find("meta", property="og:title")
    meta_desc = soup.find("meta", attrs={"name": "description"})
    meta_kw = soup.find("meta", attrs={"name": "keywords"})

    h1_tag = soup.find("h1")
    title_tag = soup.find("title")

    extracted_title = ""
    if h1_tag and h1_tag.get_text(strip=True):
        extracted_title = h1_tag.get_text(" ", strip=True)
    elif og_title and og_title.get("content"):
        extracted_title = str(og_title["content"]).strip()
    elif title_tag and title_tag.get_text(strip=True):
        extracted_title = title_tag.get_text(" ", strip=True)

    main_container = _select_main_container(soup)

    headings: list[str] = []
    for h in main_container.find_all(["h1", "h2", "h3"]):
        txt = h.get_text(" ", strip=True)
        if txt and txt not in headings:
            headings.append(txt)

    paragraphs: list[str] = []
    for p in main_container.find_all(["p", "li"]):
        txt = re.sub(r"\s+", " ", p.get_text(" ", strip=True)).strip()
        if len(txt) >= 25 and txt not in paragraphs:
            paragraphs.append(txt)

    extracted_content = "\n\n".join(paragraphs).strip()
    if not extracted_content:
        raw_text = re.sub(r"\s+", " ", main_container.get_text(" ", strip=True)).strip()
        extracted_content = raw_text[:8000]
    if not extracted_content and soup.body:
        body_text = re.sub(r"\s+", " ", soup.body.get_text(" ", strip=True)).strip()
        extracted_content = body_text[:8000]

    # Limit extracted content cleanly so prompts remain focused
    extracted_content = extracted_content[:12000]

    images: list[dict[str, str]] = []
    seen_imgs: set[str] = set()

    def _add_image_candidate(raw_src: str, alt_text: str = "") -> None:
        clean_src = (raw_src or "").strip()
        if not clean_src or clean_src.startswith("data:"):
            return
        full_src = _normalize_image_url(urljoin(source_url, clean_src))
        lowered = full_src.lower()
        if any(skip in lowered for skip in ("icon", "sprite", "pixel", "avatar", "logo", "1x1")):
            return
        if full_src not in seen_imgs:
            seen_imgs.add(full_src)
            images.append({"url": full_src, "alt": alt_text.strip()})

    for container in (main_container, soup):
        for img in container.find_all("img"):
            srcset_best = _pick_best_srcset_url(str(img.get("srcset") or img.get("data-srcset") or ""))
            candidate = (
                img.get("data-src")
                or img.get("data-lazy-src")
                or img.get("data-original")
                or srcset_best
                or img.get("src")
                or ""
            )
            _add_image_candidate(str(candidate), str(img.get("alt") or ""))
            if len(images) >= 8:
                break
        if len(images) >= 8:
            break

    if len(images) < 8:
        for meta_prop in ("og:image", "twitter:image"):
            m_tag = soup.find("meta", property=meta_prop) or soup.find("meta", attrs={"name": meta_prop})
            if m_tag and m_tag.get("content"):
                _add_image_candidate(str(m_tag["content"]), extracted_title)

    meta_kw_str = str(meta_kw["content"]).strip() if meta_kw and meta_kw.get("content") else ""
    meta_desc_str = str(meta_desc["content"]).strip() if meta_desc and meta_desc.get("content") else ""
    if not extracted_content:
        extracted_content = (meta_desc_str or extracted_title or "").strip()

    keywords = _extract_keywords_from_text(extracted_title, headings, extracted_content, meta_kw_str)
    extracted_topic = extracted_title or (headings[0] if headings else "")

    # Extract real same-domain internal links (never fabricated)
    from urllib.parse import urlparse

    source_host = (urlparse(source_url).hostname or "").lower().lstrip("www.")
    source_norm = source_url.rstrip("/")
    internal_links: list[dict[str, str]] = []
    seen_links: set[str] = {source_norm}
    skip_link_parts = ("login", "signup", "register", "cart", "checkout", "privacy", "terms", "cookie", "mailto:", "tel:", "javascript:")

    for container in (main_container, soup):
        for a_tag in container.find_all("a", href=True):
            href = str(a_tag["href"]).strip()
            if not href or href.startswith("#"):
                continue
            full_href = urljoin(source_url, href)
            parsed_href = urlparse(full_href)
            if parsed_href.scheme.lower() not in {"http", "https"}:
                continue
            href_host = (parsed_href.hostname or "").lower().lstrip("www.")
            if not source_host or href_host != source_host:
                continue
            norm_href = full_href.split("#")[0].rstrip("/")
            if not norm_href or norm_href in seen_links:
                continue
            if any(part in norm_href.lower() for part in skip_link_parts):
                continue
            label = re.sub(r"\s+", " ", a_tag.get_text(" ", strip=True)).strip()
            if len(label) < 3 or len(label) > 90:
                continue
            seen_links.add(norm_href)
            internal_links.append({"url": full_href.split("#")[0], "text": label})
            if len(internal_links) >= 5:
                break
        if len(internal_links) >= 5:
            break

    return {
        "blog_url": source_url,
        "canonical_url": canonical_url or source_url,
        "extracted_title": extracted_title,
        "extracted_topic": extracted_topic,
        "extracted_content": extracted_content,
        "meta_description_source": meta_desc_str,
        "headings": headings[:20],
        "images": images,
        "keywords": keywords,
        "internal_links": internal_links,
        "inferred_audience": "",
        "inferred_industry": "",
    }


async def extract_blog_from_url(url: str) -> dict[str, Any]:
    """Fetch and parse a blog URL safely. Raises BlogExtractionError or SecurityValidationError on failure."""
    try:
        html, final_url = await _fetch_html_safely(url)
    except SecurityValidationError:
        raise
    except httpx.TimeoutException as exc:
        raise BlogExtractionError(
            "Timed out while connecting to the blog URL. You can switch to Manual Content Entry."
        ) from exc
    except httpx.RequestError as exc:
        raise BlogExtractionError(
            f"Network error while fetching blog URL: {exc}. You can switch to Manual Content Entry."
        ) from exc

    parsed = parse_blog_html(html, final_url)
    if not parsed["extracted_content"] and not parsed["extracted_title"]:
        raise BlogExtractionError(
            "No readable article content could be extracted from this webpage. Please use Manual Content Entry."
        )
    return parsed
