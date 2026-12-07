from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.api.routes_generation import serialize_job
from backend.app.core.config import (
    UPLOADS_DIR,
    get_env_api_key,
    is_valid_configured_api_key,
    mask_api_key,
    persist_env_setting,
)
from backend.app.core.security import SecurityValidationError
from backend.app.database.session import get_db
from backend.app.models.entities import (
    AIProviderSetting,
    GeneratedDocument,
    GeneratedImage,
    GenerationJob,
    Project,
)
from backend.app.schemas.schemas import (
    DashboardStatsOut,
    OpenPathRequest,
    SettingsOut,
    SettingsUpdate,
    StorageCheckOut,
    StorageCheckRequest,
)
from backend.app.services.ai.provider import AIProviderError, MissingAPIKeyError, get_ai_provider
from backend.app.services.storage.folder_manager import check_storage_availability, open_in_file_explorer


router = APIRouter(prefix="/api", tags=["Dashboard & Settings"])


@router.get("/dashboard/stats", response_model=DashboardStatsOut)
def get_dashboard_stats(db: Session = Depends(get_db)) -> DashboardStatsOut:
    total_projects = db.query(Project).count()
    total_articles = (
        db.query(GeneratedDocument)
        .filter(GeneratedDocument.doc_type == "article", GeneratedDocument.status == "completed")
        .count()
    )
    total_ppts = (
        db.query(GeneratedDocument)
        .filter(GeneratedDocument.doc_type == "ppt", GeneratedDocument.status == "completed")
        .count()
    )
    total_pdfs = (
        db.query(GeneratedDocument)
        .filter(GeneratedDocument.doc_type == "pdf", GeneratedDocument.status == "completed")
        .count()
    )
    total_images = (
        db.query(GeneratedImage)
        .filter(GeneratedImage.status == "completed")
        .count()
    )

    today_start = (
        datetime.now()
        .astimezone()
        .replace(hour=0, minute=0, second=0, microsecond=0)
        .astimezone(timezone.utc)
        .replace(tzinfo=None)
    )
    docs_today = (
        db.query(GeneratedDocument)
        .filter(
            GeneratedDocument.doc_type.in_(["article", "ppt", "pdf"]),
            GeneratedDocument.status == "completed",
            GeneratedDocument.created_at >= today_start,
        )
        .count()
    )
    imgs_today = (
        db.query(GeneratedImage)
        .filter(GeneratedImage.status == "completed", GeneratedImage.created_at >= today_start)
        .count()
    )

    recent_jobs = (
        db.query(GenerationJob)
        .order_by(GenerationJob.created_at.desc())
        .limit(8)
        .all()
    )

    return DashboardStatsOut(
        total_projects=total_projects,
        total_articles=total_articles,
        total_ppts=total_ppts,
        total_images=total_images,
        total_pdfs=total_pdfs,
        total_generated_today=docs_today + imgs_today,
        recent_activity=[serialize_job(j) for j in recent_jobs],
    )


def _serialize_settings(setting: AIProviderSetting) -> SettingsOut:
    api_key = get_env_api_key(setting.api_key_env_var)
    try:
        fmts = json.loads(setting.default_output_formats_json)
    except Exception:
        fmts = ["article", "ppt", "image", "pdf"]
    return SettingsOut(
        provider_name=setting.provider_name,
        base_url=setting.base_url,
        text_model=setting.text_model,
        image_model=setting.image_model,
        api_key_configured=is_valid_configured_api_key(api_key),
        api_key_masked=mask_api_key(api_key),
        default_storage_path=setting.default_storage_path,
        default_word_count_min=setting.default_word_count_min,
        default_word_count_max=setting.default_word_count_max,
        default_faq_count=setting.default_faq_count,
        default_image_count=setting.default_image_count,
        default_ppt_slides=setting.default_ppt_slides,
        default_output_formats=fmts,
        default_language=setting.default_language,
    )


@router.get("/settings", response_model=SettingsOut)
def get_settings_endpoint(db: Session = Depends(get_db)) -> SettingsOut:
    setting = db.query(AIProviderSetting).first()
    if not setting:
        setting = AIProviderSetting()
        db.add(setting)
        db.commit()
        db.refresh(setting)
    return _serialize_settings(setting)


@router.put("/settings", response_model=SettingsOut)
def update_settings_endpoint(payload: SettingsUpdate, db: Session = Depends(get_db)) -> SettingsOut:
    setting = db.query(AIProviderSetting).first()
    if not setting:
        setting = AIProviderSetting()
        db.add(setting)
        db.flush()

    if payload.provider_name is not None:
        setting.provider_name = payload.provider_name.strip()
        persist_env_setting("AI_PROVIDER", setting.provider_name)
    if payload.base_url is not None:
        setting.base_url = payload.base_url.strip()
        persist_env_setting("OPENAI_BASE_URL", setting.base_url)
    if payload.text_model is not None:
        setting.text_model = payload.text_model.strip()
        persist_env_setting("OPENAI_TEXT_MODEL", setting.text_model)
    if payload.image_model is not None:
        setting.image_model = payload.image_model.strip()
        persist_env_setting("OPENAI_IMAGE_MODEL", setting.image_model)

    # Store API key ONLY in .env / environment variables, NEVER in SQLite
    if payload.api_key is not None and payload.api_key.strip():
        persist_env_setting(setting.api_key_env_var or "OPENAI_API_KEY", payload.api_key.strip())

    if payload.default_storage_path is not None:
        clean_path = payload.default_storage_path.strip()
        check = check_storage_availability(clean_path)
        if not check["writable"]:
            raise HTTPException(status_code=400, detail=check["message"])
        setting.default_storage_path = clean_path
        persist_env_setting("DEFAULT_STORAGE_PATH", clean_path)

    if payload.default_word_count_min is not None:
        setting.default_word_count_min = payload.default_word_count_min
    if payload.default_word_count_max is not None:
        setting.default_word_count_max = payload.default_word_count_max
    if payload.default_faq_count is not None:
        setting.default_faq_count = payload.default_faq_count
    if payload.default_image_count is not None:
        setting.default_image_count = payload.default_image_count
    if payload.default_ppt_slides is not None:
        setting.default_ppt_slides = payload.default_ppt_slides
    if payload.default_output_formats is not None:
        setting.default_output_formats_json = json.dumps(payload.default_output_formats)
    if payload.default_language is not None:
        setting.default_language = payload.default_language.strip()

    db.commit()
    db.refresh(setting)
    return _serialize_settings(setting)


@router.post("/settings/test-ai")
def test_ai_connection(db: Session = Depends(get_db)) -> dict:
    try:
        provider = get_ai_provider(db)
        return provider.test_connection()
    except MissingAPIKeyError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except AIProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/storage/check", response_model=StorageCheckOut)
def check_storage_endpoint(payload: StorageCheckRequest) -> StorageCheckOut:
    return StorageCheckOut(**check_storage_availability(payload.path))


def _allowed_storage_roots(db: Session) -> list[Path]:
    setting = db.query(AIProviderSetting).first()
    roots = [Path(setting.default_storage_path) if setting else Path(r"D:\Backlink_Content"), UPLOADS_DIR]
    for job_base in db.query(GenerationJob.output_base_folder).distinct().all():
        if job_base[0]:
            roots.append(Path(job_base[0]))
    return roots


@router.post("/storage/open-folder")
def open_folder_endpoint(payload: OpenPathRequest, db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        opened = open_in_file_explorer(payload.path, _allowed_storage_roots(db), expect_dir=True)
        return {"message": f"Opened folder: {opened}"}
    except SecurityValidationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not open folder: {exc}") from exc


@router.post("/storage/open-file")
def open_file_endpoint(payload: OpenPathRequest, db: Session = Depends(get_db)) -> dict[str, str]:
    try:
        opened = open_in_file_explorer(payload.path, _allowed_storage_roots(db), expect_dir=False)
        return {"message": f"Opened file: {opened}"}
    except SecurityValidationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not open file: {exc}") from exc
