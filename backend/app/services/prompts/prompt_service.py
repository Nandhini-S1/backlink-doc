from __future__ import annotations

from typing import Optional
from sqlalchemy.orm import Session

from backend.app.models.entities import Project, PromptTemplate


def resolve_prompt_template(
    db: Session,
    prompt_type: str,
    project_id: Optional[int] = None,
    explicit_prompt_id: Optional[int] = None,
) -> PromptTemplate:
    """Resolve explicit prompt -> active project override -> global default prompt."""
    if explicit_prompt_id is not None:
        tpl = (
            db.query(PromptTemplate)
            .filter(PromptTemplate.id == explicit_prompt_id, PromptTemplate.prompt_type == prompt_type)
            .first()
        )
        if tpl:
            return tpl

    if project_id is not None:
        project_tpl = (
            db.query(PromptTemplate)
            .filter(
                PromptTemplate.prompt_type == prompt_type,
                PromptTemplate.project_id == project_id,
                PromptTemplate.is_active.is_(True),
            )
            .order_by(PromptTemplate.updated_at.desc())
            .first()
        )
        if project_tpl:
            return project_tpl

    global_default = (
        db.query(PromptTemplate)
        .filter(
            PromptTemplate.prompt_type == prompt_type,
            PromptTemplate.project_id.is_(None),
            PromptTemplate.is_default.is_(True),
        )
        .first()
    )
    if global_default:
        return global_default

    fallback = db.query(PromptTemplate).filter(PromptTemplate.prompt_type == prompt_type).first()
    if fallback:
        return fallback

    raise ValueError(f"No prompt template found for type '{prompt_type}'.")


def render_prompt_placeholders(template_text: str, variables: dict[str, str]) -> str:
    """Substitute {{placeholder}} tokens safely without disturbing JSON braces."""
    rendered = template_text
    for key, value in variables.items():
        rendered = rendered.replace(f"{{{{{key}}}}}", str(value or ""))
    return rendered


def build_prompt_variables(
    project: Project,
    *,
    blog_url: str = "",
    blog_title: str = "",
    blog_content: str = "",
    primary_keyword: str = "",
    secondary_keywords: str = "",
    target_audience: str = "",
    cta_text: str = "",
    approved_article: str = "",
    image_count: int = 3,
) -> dict[str, str]:
    """Build standard placeholder dictionary from Project + generation inputs."""
    branding = project.branding
    brand_colours = (
        f"Primary {branding.primary_color}, Secondary {branding.secondary_color}, Accent {branding.accent_color}"
        if branding
        else "#2563EB, #0F172A, #10B981"
    )
    logo_path = branding.logo_path if branding else ""
    return {
        "project_name": project.name,
        "website_url": project.website_url,
        "blog_url": blog_url,
        "blog_title": blog_title,
        "blog_content": blog_content,
        "primary_keyword": primary_keyword,
        "secondary_keywords": secondary_keywords,
        "target_audience": target_audience or project.target_audience,
        "brand_colours": brand_colours,
        "logo_path": logo_path,
        "cta_text": cta_text or project.cta_text,
        "project_instructions": project.ai_writing_instructions or "Maintain clear, helpful, human writing.",
        "approved_article": approved_article,
        "image_count": str(image_count),
    }
