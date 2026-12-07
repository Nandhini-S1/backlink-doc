from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

import firebase_admin
from firebase_admin import credentials, firestore, storage
from sqlalchemy.orm import Session

from backend.app.core.config import SECRETS_DIR, get_env_api_key, persist_env_setting
from backend.app.models.entities import AIProviderSetting, GenerationJob, Project, PromptTemplate


logger = logging.getLogger(__name__)

FIREBASE_APP_NAME = "backlink_content_studio"
DEFAULT_D_DRIVE_CRED_PATH = Path(r"D:\Backlink_Content_Studio\backend\secrets\firebase-service-account.json")


class FirebaseConfigError(RuntimeError):
    """Raised when Firebase credentials or configuration are invalid or missing."""


def validate_service_account_json(raw_bytes: bytes) -> dict[str, Any]:
    """Validate uploaded Firebase Service Account JSON without exposing private key."""
    try:
        data = json.loads(raw_bytes.decode("utf-8"))
    except Exception as exc:
        raise FirebaseConfigError(f"Invalid JSON file: {exc}") from exc

    if not isinstance(data, dict) or data.get("type") != "service_account":
        raise FirebaseConfigError("JSON must be a valid Firebase service account key (type: 'service_account').")

    required_fields = ("project_id", "private_key", "client_email")
    missing = [f for f in required_fields if not str(data.get(f, "")).strip()]
    if missing:
        raise FirebaseConfigError(f"Service account JSON is missing required fields: {', '.join(missing)}")
    return data


def save_service_account_file(raw_bytes: bytes) -> dict[str, str]:
    """Validate and save Firebase service account JSON to secrets/ and store its path in .env."""
    data = validate_service_account_json(raw_bytes)
    SECRETS_DIR.mkdir(parents=True, exist_ok=True)
    target_path = SECRETS_DIR / "firebase-service-account.json"
    target_path.write_bytes(raw_bytes)

    persist_env_setting("FIREBASE_CREDENTIALS_PATH", str(target_path))
    persist_env_setting("GOOGLE_APPLICATION_CREDENTIALS", str(target_path))
    if not get_env_api_key("FIREBASE_PROJECT_ID"):
        persist_env_setting("FIREBASE_PROJECT_ID", str(data["project_id"]).strip())
    reset_firebase_app()

    return {
        "credentials_path": str(target_path),
        "project_id": str(data["project_id"]).strip(),
        "client_email": str(data["client_email"]).strip(),
    }


def reset_firebase_app() -> None:
    """Clear any cached Firebase Admin app so updated credentials take effect immediately."""
    try:
        existing = firebase_admin.get_app(FIREBASE_APP_NAME)
        firebase_admin.delete_app(existing)
    except ValueError:
        pass


def get_credentials_info(setting: Optional[AIProviderSetting]) -> dict[str, Any]:
    """Inspect current Firebase credentials file without exposing private keys."""
    env_var = setting.firebase_credentials_env_var if setting else "FIREBASE_CREDENTIALS_PATH"
    cred_path_str = get_env_api_key(env_var) or get_env_api_key("GOOGLE_APPLICATION_CREDENTIALS")
    if not cred_path_str and DEFAULT_D_DRIVE_CRED_PATH.exists():
        cred_path_str = str(DEFAULT_D_DRIVE_CRED_PATH)
    if not cred_path_str:
        return {"configured": False, "path": "", "client_email": "", "project_id": ""}

    cred_path = Path(cred_path_str)
    if not cred_path.exists() or not cred_path.is_file():
        return {"configured": False, "path": cred_path_str, "client_email": "", "project_id": ""}

    try:
        parsed = json.loads(cred_path.read_text(encoding="utf-8"))
        is_valid = (
            isinstance(parsed, dict)
            and parsed.get("type") == "service_account"
            and bool(str(parsed.get("project_id", "")).strip())
            and bool(str(parsed.get("private_key", "")).strip())
            and bool(str(parsed.get("client_email", "")).strip())
        )
        if not is_valid:
            return {"configured": False, "path": str(cred_path), "client_email": "", "project_id": ""}
        return {
            "configured": True,
            "path": str(cred_path),
            "client_email": str(parsed.get("client_email", "")),
            "project_id": str(parsed.get("project_id", "")),
        }
    except Exception:
        return {"configured": False, "path": str(cred_path), "client_email": "", "project_id": ""}


def _get_firebase_app(setting: AIProviderSetting) -> firebase_admin.App:
    """Return initialized Firebase Admin app for Firestore & Storage."""
    try:
        return firebase_admin.get_app(FIREBASE_APP_NAME)
    except ValueError:
        pass

    cred_info = get_credentials_info(setting)
    if not cred_info["configured"]:
        raise FirebaseConfigError(
            "Firebase Service Account JSON is not configured. Upload it in Settings -> Firebase Integration."
        )

    cred = credentials.Certificate(cred_info["path"])
    options: dict[str, Any] = {}
    project_id = setting.firebase_project_id or get_env_api_key("FIREBASE_PROJECT_ID") or cred_info["project_id"]
    if project_id:
        options["projectId"] = project_id
    if setting.firebase_storage_bucket:
        options["storageBucket"] = setting.firebase_storage_bucket.strip()

    return firebase_admin.initialize_app(cred, options=options, name=FIREBASE_APP_NAME)


def test_firebase_connection(db: Session) -> dict[str, Any]:
    """Verify Firestore read/write access and optional Storage bucket access."""
    setting = db.query(AIProviderSetting).first()
    if not setting:
        raise FirebaseConfigError("Settings record not initialized.")

    fb_app = _get_firebase_app(setting)
    fs_client = firestore.client(app=fb_app)
    fs_client.collection("_studio_health").document("ping").set(
        {"checked_at": datetime.utcnow().isoformat(), "status": "ok"}
    )

    bucket_checked = False
    if setting.firebase_storage_bucket:
        bucket = storage.bucket(app=fb_app)
        bucket.exists()
        bucket_checked = True

    return {
        "connected": True,
        "project_id": setting.firebase_project_id or get_credentials_info(setting)["project_id"],
        "storage_bucket": setting.firebase_storage_bucket,
        "bucket_verified": bucket_checked,
        "message": "Firebase Firestore connection verified"
        + (" (and Storage bucket verified)." if bucket_checked else "."),
    }


def _is_firebase_active(db: Session) -> Optional[AIProviderSetting]:
    setting = db.query(AIProviderSetting).first()
    if not setting or not setting.firebase_enabled:
        return None
    if not get_credentials_info(setting)["configured"]:
        return None
    return setting


def sync_project_to_firestore(db: Session, project: Project) -> bool:
    """Sync a project record to Firestore if Firebase is enabled. Never blocks local operations."""
    setting = _is_firebase_active(db)
    if not setting:
        return False
    try:
        fb_app = _get_firebase_app(setting)
        fs_client = firestore.client(app=fb_app)
        branding = project.branding
        payload = {
            "id": project.id,
            "name": project.name,
            "folder_slug": project.folder_slug,
            "website_url": project.website_url,
            "description": project.description,
            "default_keywords": project.default_keywords,
            "target_audience": project.target_audience,
            "cta_text": project.cta_text,
            "ai_writing_instructions": project.ai_writing_instructions,
            "branding": {
                "primary_color": branding.primary_color if branding else "#2563EB",
                "secondary_color": branding.secondary_color if branding else "#0F172A",
                "accent_color": branding.accent_color if branding else "#10B981",
            },
            "updated_at": datetime.utcnow().isoformat(),
        }
        fs_client.collection("projects").document(str(project.id)).set(payload)
        return True
    except Exception as exc:
        logger.warning("Firebase project sync skipped due to error: %s", exc)
        return False


def delete_project_from_firestore(db: Session, project_id: int) -> bool:
    setting = _is_firebase_active(db)
    if not setting:
        return False
    try:
        fb_app = _get_firebase_app(setting)
        firestore.client(app=fb_app).collection("projects").document(str(project_id)).delete()
        return True
    except Exception as exc:
        logger.warning("Firebase project delete sync skipped: %s", exc)
        return False


def sync_prompt_to_firestore(db: Session, tpl: PromptTemplate) -> bool:
    setting = _is_firebase_active(db)
    if not setting:
        return False
    try:
        fb_app = _get_firebase_app(setting)
        fs_client = firestore.client(app=fb_app)
        fs_client.collection("prompts").document(str(tpl.id)).set(
            {
                "id": tpl.id,
                "name": tpl.name,
                "prompt_type": tpl.prompt_type,
                "content": tpl.content,
                "is_default": tpl.is_default,
                "is_active": tpl.is_active,
                "project_id": tpl.project_id,
                "version": tpl.version,
                "updated_at": datetime.utcnow().isoformat(),
            }
        )
        return True
    except Exception as exc:
        logger.warning("Firebase prompt sync skipped: %s", exc)
        return False


def delete_prompt_from_firestore(db: Session, prompt_id: int) -> bool:
    setting = _is_firebase_active(db)
    if not setting:
        return False
    try:
        fb_app = _get_firebase_app(setting)
        firestore.client(app=fb_app).collection("prompts").document(str(prompt_id)).delete()
        return True
    except Exception as exc:
        logger.warning("Firebase prompt delete sync skipped: %s", exc)
        return False


def sync_job_to_firebase(db: Session, job: GenerationJob) -> dict[str, Any]:
    """Sync generation job metadata to Firestore and upload generated files to Firebase Storage."""
    setting = _is_firebase_active(db)
    if not setting:
        return {"synced": False, "uploaded_files": 0}

    uploaded_files: list[dict[str, str]] = []
    try:
        fb_app = _get_firebase_app(setting)
        fs_client = firestore.client(app=fb_app)

        if setting.firebase_sync_storage and setting.firebase_storage_bucket:
            bucket = storage.bucket(app=fb_app)
            project_slug = job.project.folder_slug if job.project else f"project_{job.project_id}"
            date_tag = job.created_at.strftime("%d-%m-%Y")

            for doc in job.documents:
                p = Path(doc.file_path)
                if doc.status == "completed" and p.exists() and p.is_file():
                    blob_path = f"backlink_content/{project_slug}/{date_tag}/job_{job.id}/{doc.doc_type}/{doc.file_name}"
                    blob = bucket.blob(blob_path)
                    blob.upload_from_filename(str(p))
                    uploaded_files.append({"type": doc.doc_type, "file_name": doc.file_name, "gs_path": f"gs://{bucket.name}/{blob_path}"})

            for im in job.images:
                p = Path(im.file_path)
                if im.status == "completed" and p.exists() and p.is_file():
                    blob_path = f"backlink_content/{project_slug}/{date_tag}/job_{job.id}/images/{im.file_name}"
                    blob = bucket.blob(blob_path)
                    blob.upload_from_filename(str(p))
                    uploaded_files.append({"type": "image", "file_name": im.file_name, "gs_path": f"gs://{bucket.name}/{blob_path}"})

        def _loads(raw: str, default: Any) -> Any:
            try:
                return json.loads(raw) if raw else default
            except Exception:
                return default

        fs_client.collection("generation_jobs").document(str(job.id)).set(
            {
                "id": job.id,
                "project_id": job.project_id,
                "project_name": job.project.name if job.project else "",
                "blog_title": job.blog_title,
                "blog_url": job.blog_url,
                "website_url": job.website_url,
                "primary_keyword": job.primary_keyword,
                "secondary_keywords": _loads(job.secondary_keywords_json, []),
                "selected_formats": _loads(job.selected_formats_json, []),
                "statuses": {
                    "article": job.article_status,
                    "ppt": job.ppt_status,
                    "image": job.image_status,
                    "pdf": job.pdf_status,
                    "overall": job.overall_status,
                },
                "output_date_folder": job.output_date_folder,
                "approved_article": _loads(job.approved_article_json, {}),
                "quality_report": _loads(job.quality_report_json, {}),
                "cloud_files": uploaded_files,
                "updated_at": datetime.utcnow().isoformat(),
            }
        )
        return {"synced": True, "uploaded_files": len(uploaded_files)}
    except Exception as exc:
        logger.warning("Firebase job sync skipped due to error: %s", exc)
        return {"synced": False, "uploaded_files": len(uploaded_files), "error": str(exc)}


def sync_all_to_firebase(db: Session) -> dict[str, Any]:
    """Sync all Projects, PromptTemplates, and GenerationJobs to Firebase."""
    setting = db.query(AIProviderSetting).first()
    if not setting:
        raise FirebaseConfigError("Settings record not found.")
    if not get_credentials_info(setting)["configured"]:
        raise FirebaseConfigError("Upload a Firebase Service Account JSON file first.")

    # Force initialization check before looping
    _get_firebase_app(setting)
    was_enabled = setting.firebase_enabled
    setting.firebase_enabled = True

    projects_synced = 0
    prompts_synced = 0
    jobs_synced = 0
    files_uploaded = 0
    try:
        for proj in db.query(Project).all():
            if sync_project_to_firestore(db, proj):
                projects_synced += 1
        for tpl in db.query(PromptTemplate).all():
            if sync_prompt_to_firestore(db, tpl):
                prompts_synced += 1
        for job in db.query(GenerationJob).all():
            res = sync_job_to_firebase(db, job)
            if res.get("synced"):
                jobs_synced += 1
            files_uploaded += int(res.get("uploaded_files", 0))
    finally:
        setting.firebase_enabled = was_enabled

    return {
        "projects_synced": projects_synced,
        "prompts_synced": prompts_synced,
        "jobs_synced": jobs_synced,
        "files_uploaded": files_uploaded,
        "message": (
            f"Synced {projects_synced} projects, {prompts_synced} prompts, "
            f"{jobs_synced} jobs, and {files_uploaded} cloud files to Firebase."
        ),
    }
