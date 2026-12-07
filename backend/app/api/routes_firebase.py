from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.app.core.config import get_env_api_key, persist_env_setting
from backend.app.database.session import get_db
from backend.app.models.entities import AIProviderSetting
from backend.app.services.firebase.firebase_service import (
    FirebaseConfigError,
    get_credentials_info,
    reset_firebase_app,
    save_service_account_file,
    sync_all_to_firebase,
    test_firebase_connection,
)


router = APIRouter(prefix="/api/firebase", tags=["Firebase"])


class FirebaseStatusOut(BaseModel):
    firebase_enabled: bool
    firebase_sync_storage: bool
    firebase_project_id: str
    firebase_storage_bucket: str
    credentials_configured: bool
    client_email: str


class FirebaseConfigUpdate(BaseModel):
    firebase_enabled: Optional[bool] = None
    firebase_sync_storage: Optional[bool] = None
    firebase_project_id: Optional[str] = None
    firebase_storage_bucket: Optional[str] = None


def _get_or_create_setting(db: Session) -> AIProviderSetting:
    setting = db.query(AIProviderSetting).first()
    if not setting:
        setting = AIProviderSetting()
        db.add(setting)
        db.commit()
        db.refresh(setting)
    return setting


def _serialize_firebase_status(setting: AIProviderSetting) -> FirebaseStatusOut:
    cred_info = get_credentials_info(setting)
    project_id = setting.firebase_project_id or get_env_api_key("FIREBASE_PROJECT_ID") or cred_info.get("project_id", "")
    return FirebaseStatusOut(
        firebase_enabled=bool(setting.firebase_enabled),
        firebase_sync_storage=bool(setting.firebase_sync_storage),
        firebase_project_id=project_id,
        firebase_storage_bucket=setting.firebase_storage_bucket or get_env_api_key("FIREBASE_STORAGE_BUCKET") or "",
        credentials_configured=bool(cred_info["configured"]),
        client_email=str(cred_info.get("client_email", "")),
    )


@router.get("/status", response_model=FirebaseStatusOut)
def get_firebase_status(db: Session = Depends(get_db)) -> FirebaseStatusOut:
    setting = _get_or_create_setting(db)
    return _serialize_firebase_status(setting)


@router.put("/config", response_model=FirebaseStatusOut)
def update_firebase_config(payload: FirebaseConfigUpdate, db: Session = Depends(get_db)) -> FirebaseStatusOut:
    setting = _get_or_create_setting(db)

    if payload.firebase_enabled is not None:
        if payload.firebase_enabled and not get_credentials_info(setting)["configured"]:
            raise HTTPException(
                status_code=400,
                detail="Upload a valid Firebase Service Account JSON before enabling Firebase Sync.",
            )
        setting.firebase_enabled = payload.firebase_enabled
        persist_env_setting("FIREBASE_ENABLED", "true" if payload.firebase_enabled else "false")

    if payload.firebase_sync_storage is not None:
        setting.firebase_sync_storage = payload.firebase_sync_storage

    if payload.firebase_project_id is not None:
        setting.firebase_project_id = payload.firebase_project_id.strip()
        persist_env_setting("FIREBASE_PROJECT_ID", setting.firebase_project_id)

    if payload.firebase_storage_bucket is not None:
        setting.firebase_storage_bucket = payload.firebase_storage_bucket.strip()
        persist_env_setting("FIREBASE_STORAGE_BUCKET", setting.firebase_storage_bucket)

    reset_firebase_app()
    db.commit()
    db.refresh(setting)
    return _serialize_firebase_status(setting)


@router.post("/upload-credentials", response_model=FirebaseStatusOut)
async def upload_firebase_credentials(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> FirebaseStatusOut:
    raw = await file.read()
    if not raw or len(raw) > 256 * 1024:
        raise HTTPException(status_code=400, detail="Service account JSON must be non-empty and under 256 KB.")

    try:
        info = save_service_account_file(raw)
    except FirebaseConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    setting = _get_or_create_setting(db)
    setting.firebase_project_id = info["project_id"]
    if not setting.firebase_storage_bucket and info["project_id"]:
        setting.firebase_storage_bucket = f"{info['project_id']}.firebasestorage.app"
        persist_env_setting("FIREBASE_STORAGE_BUCKET", setting.firebase_storage_bucket)
    db.commit()
    db.refresh(setting)
    return _serialize_firebase_status(setting)


@router.post("/test")
def test_firebase(db: Session = Depends(get_db)) -> dict:
    try:
        return test_firebase_connection(db)
    except FirebaseConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Firebase connection failed: {exc}") from exc


@router.post("/sync-all")
def sync_all_firebase(db: Session = Depends(get_db)) -> dict:
    try:
        return sync_all_to_firebase(db)
    except FirebaseConfigError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Firebase sync failed: {exc}") from exc
