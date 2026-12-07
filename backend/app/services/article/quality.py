from __future__ import annotations

import re
from collections import Counter

from backend.app.schemas.schemas import QualityCheckResult, StructuredArticle


AI_CLICHE_PHRASES = [
    "in today's fast-paced world",
    "in today's digital landscape",
    "delve into",
    "delving into",
    "rich tapestry",
    "unlock the power of",
    "game-changer",
    "game changer",
    "testament to",
    "embark on a journey",
    "navigate the complexities",
    "at the end of the day",
    "it is important to note that",
    "in conclusion, it is clear",
    "moreover,",
    "furthermore,",
    "elevate your",
    "seamless experience",
]


def count_words(text: str) -> int:
    return len(re.findall(r"\b[\w'-]+\b", text or ""))


def count_article_body_words(article: StructuredArticle) -> int:
    """Count words in article body ONLY (excluding SEO metadata, tags, and field labels)."""
    parts: list[str] = [article.h1, article.introduction]
    for sec in article.sections:
        parts.append(sec.heading)
        parts.append(sec.body)
        for sub in sec.subsections:
            parts.append(sub.heading)
            parts.append(sub.body)
    parts.append(article.middle_cta)
    for faq in article.faqs:
        parts.append(faq.question)
        parts.append(faq.answer)
    parts.append(article.conclusion)
    return count_words(" ".join(parts))


def _count_syllables(word: str) -> int:
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 1
    vowels = "aeiouy"
    count = 0
    prev_vowel = False
    for ch in w:
        is_v = ch in vowels
        if is_v and not prev_vowel:
            count += 1
        prev_vowel = is_v
    if w.endswith("e") and count > 1:
        count -= 1
    return max(1, count)


def compute_flesch_reading_ease(text: str) -> tuple[float, str]:
    sentences = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
    words = re.findall(r"[A-Za-z']+", text)
    if not sentences or not words:
        return 0.0, "Insufficient text"
    syllables = sum(_count_syllables(w) for w in words)
    asl = len(words) / len(sentences)
    asw = syllables / len(words)
    score = round(206.835 - (1.015 * asl) - (84.6 * asw), 1)
    score = max(0.0, min(100.0, score))
    if score >= 70:
        label = "Easy & conversational"
    elif score >= 50:
        label = "Clear & accessible"
    elif score >= 35:
        label = "Moderately technical"
    else:
        label = "Dense / complex"
    return score, label


def _ngrams(tokens: list[str], n: int) -> set[tuple[str, ...]]:
    if len(tokens) < n:
        return set()
    return {tuple(tokens[i : i + n]) for i in range(len(tokens) - n + 1)}


def compute_source_similarity(article_text: str, source_text: str) -> float:
    """Compute 4-gram Jaccard/containment overlap against extracted source blog text."""
    art_tokens = re.findall(r"[a-z0-9]+", (article_text or "").lower())
    src_tokens = re.findall(r"[a-z0-9]+", (source_text or "").lower())
    if len(art_tokens) < 6 or len(src_tokens) < 6:
        return 0.0
    art_4 = _ngrams(art_tokens, 4)
    src_4 = _ngrams(src_tokens, 4)
    if not art_4:
        return 0.0
    overlap = len(art_4.intersection(src_4))
    return round((overlap / len(art_4)) * 100.0, 1)


def evaluate_article_quality(
    article: StructuredArticle,
    primary_keyword: str,
    source_text: str = "",
    word_min: int = 350,
    word_max: int = 400,
) -> QualityCheckResult:
    """Run local quality, SEO, readability, repetition, similarity, and factual checks."""
    body_parts = [article.introduction]
    headings_text: list[str] = []
    for sec in article.sections:
        headings_text.append(sec.heading)
        body_parts.append(sec.body)
        for sub in sec.subsections:
            headings_text.append(sub.heading)
            body_parts.append(sub.body)
    body_parts.append(article.middle_cta)
    for faq in article.faqs:
        headings_text.append(faq.question)
        body_parts.append(faq.answer)
    body_parts.append(article.conclusion)

    full_body_prose = " ".join(body_parts)
    body_word_count = count_article_body_words(article)
    # Allow slight natural tolerance of +-25 words around configured target
    word_count_in_range = (word_min - 25) <= body_word_count <= (word_max + 35)

    kw = (primary_keyword or "").strip().lower()
    kw_checks = {
        "seo_title": bool(kw and kw in article.seo_title.lower()),
        "meta_description": bool(kw and kw in article.meta_description.lower()),
        "h1": bool(kw and kw in article.h1.lower()),
        "introduction": bool(kw and kw in article.introduction.lower()),
        "headings": bool(kw and any(kw in h.lower() for h in headings_text)),
        "conclusion": bool(kw and kw in article.conclusion.lower()),
    }

    kw_density = 0.0
    if kw and body_word_count > 0:
        kw_occurrences = len(re.findall(re.escape(kw), full_body_prose.lower()))
        kw_words = max(1, count_words(kw))
        kw_density = round((kw_occurrences * kw_words / body_word_count) * 100.0, 2)

    readability_score, readability_label = compute_flesch_reading_ease(full_body_prose)

    # Repetition warnings: 3-word phrases appearing >= 4 times
    words_lower = re.findall(r"[a-z']+", full_body_prose.lower())
    trigrams = Counter(" ".join(words_lower[i : i + 3]) for i in range(max(0, len(words_lower) - 2)))
    repetition_warnings = [
        f"Phrase '{phrase}' repeated {cnt} times."
        for phrase, cnt in trigrams.most_common(5)
        if cnt >= 4
    ]
    if kw_density > 3.5:
        repetition_warnings.append(f"Primary keyword density is high ({kw_density}%). Reduce repetition.")

    # AI cliché warnings
    combined_lower = f"{article.h1} {full_body_prose}".lower()
    ai_cliche_warnings = [
        f"Contains generic AI cliché phrase: '{phrase}'"
        for phrase in AI_CLICHE_PHRASES
        if phrase in combined_lower
    ]

    # Source similarity
    similarity_pct = compute_source_similarity(full_body_prose, source_text)

    # Factual consistency: detect percentages or multi-digit numbers absent from source
    factual_warnings: list[str] = []
    if source_text:
        src_nums = set(re.findall(r"\b\d+(?:\.\d+)?%?", source_text))
        art_nums = set(re.findall(r"\b\d+(?:\.\d+)?%?", full_body_prose))
        unmatched = [n for n in sorted(art_nums) if n not in src_nums and (n.endswith("%") or len(n) >= 3)]
        if unmatched:
            factual_warnings.append(
                f"Numbers/percentages not found in source text ({', '.join(unmatched[:5])}). Verify accuracy before export."
            )

    # Score calculation
    score = 100
    if not word_count_in_range:
        score -= 12
    if len(article.seo_title) > 60:
        score -= 8
    if len(article.meta_description) > 160:
        score -= 8
    if len(article.faqs) != 5:
        score -= 10
    if kw:
        missing_kw = sum(1 for v in kw_checks.values() if not v)
        score -= missing_kw * 4
    score -= len(repetition_warnings) * 5
    score -= len(ai_cliche_warnings) * 6
    if similarity_pct > 20.0:
        score -= 15
    score -= len(factual_warnings) * 5
    score = max(0, min(100, score))

    passed = (
        len(article.faqs) >= 3
        and similarity_pct <= 35.0
        and len(article.seo_title.strip()) > 0
        and len(article.h1.strip()) > 0
    )

    return QualityCheckResult(
        overall_score=score,
        body_word_count=body_word_count,
        word_count_target=f"{word_min}-{word_max} words",
        word_count_in_range=word_count_in_range,
        seo_title_length=len(article.seo_title),
        meta_description_length=len(article.meta_description),
        faq_count=len(article.faqs),
        readability_score=readability_score,
        readability_label=readability_label,
        keyword_checks=kw_checks,
        keyword_density_percent=kw_density,
        repetition_warnings=repetition_warnings,
        ai_cliche_warnings=ai_cliche_warnings,
        source_similarity_percent=similarity_pct,
        factual_consistency_warnings=factual_warnings,
        plagiarism_disclaimer=(
            "Local n-gram similarity & quality check only. No external plagiarism detection API is connected; "
            "this check does not certify zero plagiarism or 100% human authorship."
        ),
        passed=passed,
    )
