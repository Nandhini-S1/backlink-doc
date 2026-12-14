from __future__ import annotations

from backend.app.schemas.schemas import (
    ArticleFAQ,
    ArticleSection,
    ArticleSubsection,
    StructuredArticle,
)
from backend.app.services.ai.provider import AIProvider


def _coerce_article(data: dict, fallback_keyword: str, fallback_cta: str) -> StructuredArticle:
    """Normalize AI JSON output into a valid StructuredArticle model."""
    sections: list[ArticleSection] = []
    for raw_sec in data.get("sections", []) or []:
        if not isinstance(raw_sec, dict):
            continue
        subs: list[ArticleSubsection] = []
        for raw_sub in raw_sec.get("subsections", []) or []:
            if isinstance(raw_sub, dict) and raw_sub.get("heading"):
                subs.append(
                    ArticleSubsection(
                        heading=str(raw_sub.get("heading", "")).strip(),
                        body=str(raw_sub.get("body", "")).strip(),
                    )
                )
        sections.append(
            ArticleSection(
                heading=str(raw_sec.get("heading", "Key Insights")).strip(),
                body=str(raw_sec.get("body", "")).strip(),
                subsections=subs,
            )
        )

    faqs: list[ArticleFAQ] = []
    for raw_faq in data.get("faqs", []) or []:
        if isinstance(raw_faq, dict) and raw_faq.get("question"):
            faqs.append(
                ArticleFAQ(
                    question=str(raw_faq.get("question", "")).strip(),
                    answer=str(raw_faq.get("answer", "")).strip(),
                )
            )

    raw_tags = data.get("tags", [])
    if isinstance(raw_tags, str):
        tags = [t.strip() for t in raw_tags.split(",") if t.strip()]
    elif isinstance(raw_tags, list):
        tags = [str(t).strip() for t in raw_tags if str(t).strip()]
    else:
        tags = [fallback_keyword] if fallback_keyword else []

    seo_title = str(data.get("seo_title", "")).strip()[:60]
    meta_desc = str(data.get("meta_description", "")).strip()[:160]

    return StructuredArticle(
        seo_title=seo_title or str(data.get("h1", "Editorial Article"))[:60],
        meta_description=meta_desc,
        h1=str(data.get("h1", seo_title or "Editorial Article")).strip(),
        introduction=str(data.get("introduction", "")).strip(),
        sections=sections,
        middle_cta=str(data.get("middle_cta", "")).strip() or fallback_cta,
        faqs=faqs[:5],
        conclusion=str(data.get("conclusion", "")).strip(),
        tags=tags,
    )


def article_to_plain_summary(article: StructuredArticle) -> str:
    """Convert a StructuredArticle into readable plain text for PPT and Image prompts."""
    lines = [
        f"Title: {article.h1}",
        f"Introduction: {article.introduction}",
    ]
    for sec in article.sections:
        lines.append(f"Section - {sec.heading}: {sec.body}")
        for sub in sec.subsections:
            lines.append(f"  {sub.heading}: {sub.body}")
    if article.middle_cta:
        lines.append(f"CTA: {article.middle_cta}")
    for faq in article.faqs:
        lines.append(f"FAQ - {faq.question}: {faq.answer}")
    lines.append(f"Conclusion: {article.conclusion}")
    return "\n".join(lines)


def generate_structured_article(
    ai_provider: AIProvider,
    rendered_prompt: str,
    fallback_keyword: str = "",
    fallback_cta: str = "",
) -> StructuredArticle:
    """Generate a human-quality StructuredArticle using the configured AI provider."""
    system_prompt = (
        "You are a 100% human editorial writer—never sound like AI. "
        "Write in a vivid, engaging, conversational human voice with varied sentence lengths, "
        "concrete real-world examples, smooth transitions between paragraphs, and zero AI clichés or robotic fillers "
        "(never use phrases like 'delve into', 'rich tapestry', 'game-changer', 'unlock the power', "
        "'fast-paced world', 'navigate the complexities', 'in conclusion', 'moreover', or 'furthermore'). "
        "Ensure the article body is at least 350 words (and well over 350 characters) of original, "
        "trustworthy content without fabricating statistics or credentials. Write a meaningful, takeaway-driven "
        "conclusion summarizing the article's core value, include 10 to 12 relevant SEO tags (more than 8), and return strict JSON."
    )
    raw = ai_provider.generate_json(system_prompt=system_prompt, user_prompt=rendered_prompt, temperature=0.7)
    return _coerce_article(raw, fallback_keyword=fallback_keyword, fallback_cta=fallback_cta)
