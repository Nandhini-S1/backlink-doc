from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.database.session import get_db
from backend.app.models.entities import Project, PromptTemplate, PromptVersion
from backend.app.schemas.schemas import (
    PromptPreviewRequest,
    PromptTemplateCreate,
    PromptTemplateOut,
    PromptTemplateUpdate,
    PromptVersionOut,
)
from backend.app.services.firebase.firebase_service import (
    delete_prompt_from_firestore,
    sync_prompt_to_firestore,
)
from backend.app.services.prompts.prompt_service import build_prompt_variables, render_prompt_placeholders


router = APIRouter(prefix="/api/prompts", tags=["Prompts"])


def _serialize_prompt(tpl: PromptTemplate) -> PromptTemplateOut:
    return PromptTemplateOut(
        id=tpl.id,
        name=tpl.name,
        prompt_type=tpl.prompt_type,
        content=tpl.content,
        default_content=tpl.default_content,
        is_default=tpl.is_default,
        is_active=tpl.is_active,
        project_id=tpl.project_id,
        project_name=tpl.project.name if tpl.project else None,
        version=tpl.version,
        created_at=tpl.created_at,
        updated_at=tpl.updated_at,
        versions=[PromptVersionOut.model_validate(v) for v in tpl.versions],
    )


@router.get("", response_model=list[PromptTemplateOut])
def list_prompts(
    prompt_type: Optional[str] = Query(None),
    project_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
) -> list[PromptTemplateOut]:
    query = db.query(PromptTemplate)
    if prompt_type:
        query = query.filter(PromptTemplate.prompt_type == prompt_type)
    if project_id is not None:
        query = query.filter(
            (PromptTemplate.project_id == project_id) | (PromptTemplate.project_id.is_(None))
        )
    items = query.order_by(PromptTemplate.is_default.desc(), PromptTemplate.id.asc()).all()
    return [_serialize_prompt(i) for i in items]


@router.post("", response_model=PromptTemplateOut, status_code=status.HTTP_201_CREATED)
def create_prompt(payload: PromptTemplateCreate, db: Session = Depends(get_db)) -> PromptTemplateOut:
    if payload.project_id is not None:
        project = db.query(Project).filter(Project.id == payload.project_id).first()
        if not project:
            raise HTTPException(status_code=404, detail="Selected project not found.")

    tpl = PromptTemplate(
        name=payload.name.strip(),
        prompt_type=payload.prompt_type,
        content=payload.content,
        default_content=payload.content,
        is_default=False,
        is_active=payload.is_active,
        project_id=payload.project_id,
        version=1,
    )
    db.add(tpl)
    db.flush()
    db.add(
        PromptVersion(
            template_id=tpl.id,
            version_number=1,
            content=payload.content,
            change_note="Created custom template",
        )
    )
    db.commit()
    db.refresh(tpl)
    sync_prompt_to_firestore(db, tpl)
    return _serialize_prompt(tpl)


@router.put("/{prompt_id}", response_model=PromptTemplateOut)
def update_prompt(prompt_id: int, payload: PromptTemplateUpdate, db: Session = Depends(get_db)) -> PromptTemplateOut:
    tpl = db.query(PromptTemplate).filter(PromptTemplate.id == prompt_id).first()
    if not tpl:
        raise HTTPException(status_code=404, detail="Prompt template not found.")

    if payload.name is not None:
        tpl.name = payload.name.strip()
    if payload.is_active is not None:
        tpl.is_active = payload.is_active
    if payload.project_id is not None and not tpl.is_default:
        tpl.project_id = payload.project_id

    if payload.content is not None and payload.content != tpl.content:
        tpl.version += 1
        tpl.content = payload.content
        db.add(
            PromptVersion(
                template_id=tpl.id,
                version_number=tpl.version,
                content=payload.content,
                change_note=payload.change_note or "Updated prompt content",
            )
        )

    db.commit()
    db.refresh(tpl)
    sync_prompt_to_firestore(db, tpl)
    return _serialize_prompt(tpl)


@router.post("/{prompt_id}/restore", response_model=PromptTemplateOut)
def restore_default_prompt(prompt_id: int, db: Session = Depends(get_db)) -> PromptTemplateOut:
    tpl = db.query(PromptTemplate).filter(PromptTemplate.id == prompt_id).first()
    if not tpl:
        raise HTTPException(status_code=404, detail="Prompt template not found.")

    if tpl.content != tpl.default_content:
        tpl.version += 1
        tpl.content = tpl.default_content
        db.add(
            PromptVersion(
                template_id=tpl.id,
                version_number=tpl.version,
                content=tpl.default_content,
                change_note="Restored to default prompt",
            )
        )
        db.commit()
        db.refresh(tpl)
        sync_prompt_to_firestore(db, tpl)
    return _serialize_prompt(tpl)


@router.delete("/{prompt_id}")
def delete_prompt(prompt_id: int, db: Session = Depends(get_db)) -> dict[str, str]:
    tpl = db.query(PromptTemplate).filter(PromptTemplate.id == prompt_id).first()
    if not tpl:
        raise HTTPException(status_code=404, detail="Prompt template not found.")
    if tpl.is_default:
        raise HTTPException(status_code=400, detail="Global default prompt templates cannot be deleted.")
    db.delete(tpl)
    db.commit()
    delete_prompt_from_firestore(db, prompt_id)
    return {"message": f"Prompt template '{tpl.name}' deleted."}


@router.post("/preview")
def preview_prompt(payload: PromptPreviewRequest, db: Session = Depends(get_db)) -> dict[str, str]:
    project = None
    if payload.project_id is not None:
        project = db.query(Project).filter(Project.id == payload.project_id).first()
    if not project:
        project = db.query(Project).first()

    if project:
        vars_map = build_prompt_variables(
            project,
            blog_url=payload.blog_url,
            blog_title=payload.blog_title,
            blog_content=payload.blog_content,
            primary_keyword=payload.primary_keyword,
            secondary_keywords=payload.secondary_keywords,
            target_audience=payload.target_audience or project.target_audience,
            cta_text=payload.cta_text or project.cta_text,
            approved_article="Sample approved article text for preview.",
        )
    else:
        vars_map = {
            "project_name": "Sample Project",
            "website_url": "https://example.com/",
            "blog_url": payload.blog_url,
            "blog_title": payload.blog_title,
            "blog_content": payload.blog_content,
            "primary_keyword": payload.primary_keyword,
            "secondary_keywords": payload.secondary_keywords,
            "target_audience": payload.target_audience,
            "brand_colours": "#2563EB, #0F172A, #10B981",
            "logo_path": "",
            "cta_text": payload.cta_text or "Visit our website today.",
            "project_instructions": "Maintain natural human tone.",
            "approved_article": "Sample approved article text for preview.",
            "image_count": "3",
        }

    return {"rendered_prompt": render_prompt_placeholders(payload.content, vars_map)}
