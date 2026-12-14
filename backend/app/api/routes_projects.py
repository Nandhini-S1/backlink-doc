from __future__ import annotations

import base64
import json
import uuid
from io import BytesIO
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from PIL import Image
from sqlalchemy.orm import Session

from backend.app.core.config import LOGOS_DIR
from backend.app.core.security import (
    ALLOWED_IMAGE_EXTENSIONS,
    MAX_LOGO_UPLOAD_BYTES,
    SecurityValidationError,
    sanitize_folder_segment,
    validate_external_url,
    validate_hex_color,
)
from backend.app.database.seed import generate_default_logo
from backend.app.database.session import get_db
from backend.app.models.entities import PptGenerationHistory, Project, ProjectBranding, ProjectPptTemplate
from backend.app.schemas.schemas import ProjectBrandingOut, ProjectCreate, ProjectOut, ProjectUpdate
from backend.app.services.firebase.firebase_service import (
    delete_project_from_firestore,
    sync_project_to_firestore,
)
from backend.app.services.powerpoint.templates import (
    ensure_project_ppt_templates,
    list_all_design_patterns,
    pattern_as_dashboard_item,
)


router = APIRouter(prefix="/api/projects", tags=["Projects"])


def serialize_project(project: Project) -> ProjectOut:
    branding = project.branding
    logo_path = branding.logo_path if branding else ""
    if branding and branding.logo_data_b64 and (not logo_path or not Path(logo_path).exists()):
        LOGOS_DIR.mkdir(parents=True, exist_ok=True)
        restored = LOGOS_DIR / (Path(logo_path).name if logo_path else f"project_{project.id}.png")
        restored.write_bytes(base64.b64decode(branding.logo_data_b64))
        logo_path = str(restored)
    logo_filename = Path(logo_path).name if logo_path else ""
    logo_url = f"/api/logos/{logo_filename}" if logo_filename and Path(logo_path).exists() else ""
    return ProjectOut(
        id=project.id,
        name=project.name,
        folder_slug=project.folder_slug,
        website_url=project.website_url,
        description=project.description,
        default_keywords=project.default_keywords,
        target_audience=project.target_audience,
        cta_text=project.cta_text,
        ai_writing_instructions=project.ai_writing_instructions,
        branding=ProjectBrandingOut(
            logo_path=logo_path,
            logo_url=logo_url,
            primary_color=branding.primary_color if branding else "#2563EB",
            secondary_color=branding.secondary_color if branding else "#0F172A",
            accent_color=branding.accent_color if branding else "#10B981",
        ),
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


@router.get("", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db)) -> list[ProjectOut]:
    projects = db.query(Project).order_by(Project.id.asc()).all()
    return [serialize_project(p) for p in projects]


@router.get("/ppt-designs")
def list_all_project_ppt_designs(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    """Return all 10 dynamic PPT design patterns along with each project's last-used pattern and count."""
    projects = db.query(Project).order_by(Project.id.asc()).all()
    patterns = list_all_design_patterns()
    pat_map = {p["id"]: p["name"] for p in patterns}
    result: list[dict[str, Any]] = []
    for proj in projects:
        history_rows = (
            db.query(PptGenerationHistory)
            .filter(PptGenerationHistory.project_id == proj.id)
            .order_by(PptGenerationHistory.id.desc())
            .all()
        )
        last_hist = history_rows[0] if history_rows else None
        result.append(
            {
                "project_id": proj.id,
                "project_name": proj.name,
                "total_assigned_templates": len(patterns),
                "total_ppts_generated": len(history_rows),
                "last_used_template_id": last_hist.template_id if last_hist else None,
                "last_used_template_name": pat_map.get(last_hist.template_id, "") if last_hist else None,
                "templates": [pattern_as_dashboard_item(p, proj.id) for p in patterns],
            }
        )
    return result


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: int, db: Session = Depends(get_db)) -> ProjectOut:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    return serialize_project(project)


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)) -> ProjectOut:
    name = payload.name.strip()
    if db.query(Project).filter(Project.name.ilike(name)).first():
        raise HTTPException(status_code=400, detail=f"Project '{name}' already exists.")

    try:
        website_url = validate_external_url(payload.website_url, resolve_dns=False)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    p_color = validate_hex_color(payload.primary_color, "#2563EB")
    s_color = validate_hex_color(payload.secondary_color, "#0F172A")
    a_color = validate_hex_color(payload.accent_color, "#10B981")

    logo_path = generate_default_logo(name, p_color, a_color)

    project = Project(
        name=name,
        folder_slug=sanitize_folder_segment(name),
        website_url=website_url,
        description=payload.description.strip(),
        default_keywords=payload.default_keywords.strip(),
        target_audience=payload.target_audience.strip(),
        cta_text=payload.cta_text.strip(),
        ai_writing_instructions=payload.ai_writing_instructions.strip(),
    )
    db.add(project)
    db.flush()

    branding = ProjectBranding(
        project_id=project.id,
        logo_path=str(logo_path),
        primary_color=p_color,
        secondary_color=s_color,
        accent_color=a_color,
    )
    db.add(branding)
    db.flush()
    ensure_project_ppt_templates(db, project)
    db.commit()
    db.refresh(project)
    sync_project_to_firestore(db, project)
    return serialize_project(project)


@router.put("/{project_id}", response_model=ProjectOut)
def update_project(project_id: int, payload: ProjectUpdate, db: Session = Depends(get_db)) -> ProjectOut:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    if payload.name is not None:
        new_name = payload.name.strip()
        dup = db.query(Project).filter(Project.name.ilike(new_name), Project.id != project_id).first()
        if dup:
            raise HTTPException(status_code=400, detail=f"Another project named '{new_name}' already exists.")
        project.name = new_name
        project.folder_slug = sanitize_folder_segment(new_name)

    if payload.website_url is not None:
        try:
            project.website_url = validate_external_url(payload.website_url, resolve_dns=False)
        except SecurityValidationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    if payload.description is not None:
        project.description = payload.description.strip()
    if payload.default_keywords is not None:
        project.default_keywords = payload.default_keywords.strip()
    if payload.target_audience is not None:
        project.target_audience = payload.target_audience.strip()
    if payload.cta_text is not None:
        project.cta_text = payload.cta_text.strip()
    if payload.ai_writing_instructions is not None:
        project.ai_writing_instructions = payload.ai_writing_instructions.strip()

    branding = project.branding
    if not branding:
        branding = ProjectBranding(project_id=project.id)
        db.add(branding)
        db.flush()

    if payload.primary_color is not None:
        branding.primary_color = validate_hex_color(payload.primary_color, branding.primary_color)
    if payload.secondary_color is not None:
        branding.secondary_color = validate_hex_color(payload.secondary_color, branding.secondary_color)
    if payload.accent_color is not None:
        branding.accent_color = validate_hex_color(payload.accent_color, branding.accent_color)

    db.commit()
    db.refresh(project)
    sync_project_to_firestore(db, project)
    return serialize_project(project)


@router.delete("/{project_id}")
def delete_project(project_id: int, db: Session = Depends(get_db)) -> dict[str, str]:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")
    name = project.name
    db.delete(project)
    db.commit()
    delete_project_from_firestore(db, project_id)
    return {"message": f"Project '{name}' deleted successfully."}


@router.post("/{project_id}/logo", response_model=ProjectOut)
async def upload_project_logo(
    project_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> ProjectOut:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    orig_name = file.filename or "logo.png"
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Invalid logo format. Only PNG, JPG, JPEG, and WEBP images are supported.",
        )

    content = await file.read()
    if not content or len(content) > MAX_LOGO_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="Logo file must be non-empty and under 5 MB.")

    try:
        with Image.open(BytesIO(content)) as img:
            img.verify()
        with Image.open(BytesIO(content)) as img2:
            if img2.mode not in ("RGB", "RGBA"):
                img2 = img2.convert("RGBA")
            img2.thumbnail((512, 512), Image.Resampling.LANCZOS)
            LOGOS_DIR.mkdir(parents=True, exist_ok=True)
            safe_slug = sanitize_folder_segment(project.name).lower()
            out_name = f"{safe_slug}_{uuid.uuid4().hex[:8]}.png"
            out_path = LOGOS_DIR / out_name
            img2.save(out_path, format="PNG")
            logo_b64 = base64.b64encode(out_path.read_bytes()).decode("ascii")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Uploaded file is not a valid image: {exc}") from exc

    branding = project.branding
    if not branding:
        branding = ProjectBranding(project_id=project.id)
        db.add(branding)
        db.flush()
    branding.logo_path = str(out_path)
    branding.logo_data_b64 = logo_b64
    try:
        db.commit()
        db.refresh(project)
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to save project logo metadata: {exc}") from exc
    sync_project_to_firestore(db, project)
    return serialize_project(project)
