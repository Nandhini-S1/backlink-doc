from __future__ import annotations

import json
import os
import subprocess
import sys
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

from backend.app.core.security import (
    SecurityValidationError,
    ensure_path_within_roots,
    sanitize_folder_segment,
)


class StorageUnavailableError(RuntimeError):
    """Raised when the configured storage drive or folder is unavailable or not writable."""


@dataclass
class GenerationFolderSet:
    base_folder: Path
    project_folder: Path
    date_folder: Path
    run_folder: Path
    article_dir: Path
    ppt_dir: Path
    images_dir: Path
    pdf_dir: Path
    video_dir: Path
    source_dir: Path
    metadata_dir: Path
    article_file: Path
    ppt_file: Path
    pdf_file: Path
    video_file: Path
    source_file: Path
    metadata_file: Path


def check_storage_availability(path_str: str) -> dict[str, Any]:
    """Verify whether the target storage location exists or can be created and written to."""
    raw = (path_str or "").strip()
    if not raw:
        return {
            "path": raw,
            "exists": False,
            "parent_exists": False,
            "writable": False,
            "message": "Storage path cannot be empty.",
        }

    target = Path(raw)
    anchor = Path(target.anchor) if target.anchor else target
    if target.anchor and not anchor.exists():
        return {
            "path": str(target),
            "exists": False,
            "parent_exists": False,
            "writable": False,
            "message": f"Drive or root '{target.anchor}' is unavailable. Select an available drive in Settings.",
        }

    exists = target.exists()
    parent_exists = target.parent.exists() if not exists else True
    probe_dir = target if exists else (target.parent if target.parent.exists() else anchor)

    writable = False
    message = ""
    probe_file = probe_dir / f".bcs_write_probe_{uuid.uuid4().hex[:8]}.tmp"
    try:
        probe_dir.mkdir(parents=True, exist_ok=True)
        probe_file.write_text("ok", encoding="utf-8")
        probe_file.unlink(missing_ok=True)
        writable = True
        message = (
            f"Storage path '{target}' is available and writable."
            if exists
            else f"Drive is writable; folder '{target}' will be created automatically."
        )
    except Exception as exc:
        message = f"Storage location '{target}' is not writable: {exc}"
    finally:
        try:
            probe_file.unlink(missing_ok=True)
        except Exception:
            pass

    return {
        "path": str(target),
        "exists": exists,
        "parent_exists": parent_exists,
        "writable": writable,
        "message": message,
    }


def _folder_has_existing_generation(run_root: Path) -> bool:
    """Check if a date folder already contains generated outputs so we never overwrite."""
    if not run_root.exists():
        return False
    for sub in ("Article", "PPT", "Images", "PDF", "Metadata"):
        sub_path = run_root / sub
        if sub_path.exists() and any(sub_path.iterdir()):
            return True
    return False


def build_short_title_slug(title: str, fallback: str = "Document", max_words: int = 5, max_len: int = 40) -> str:
    """Build a short, filesystem-safe filename prefix from the document title."""
    words = [w for w in (title or "").strip().split() if w]
    short_raw = " ".join(words[:max_words])[:max_len].strip()
    return sanitize_folder_segment(short_raw, fallback=fallback)


def prepare_generation_folders(
    base_storage_path: str,
    project_name: str,
    target_date: Optional[date] = None,
    doc_title: str = "",
) -> GenerationFolderSet:
    """Create project-wise and date-wise folder hierarchy without overwriting existing outputs."""
    status = check_storage_availability(base_storage_path)
    if not status["writable"]:
        raise StorageUnavailableError(status["message"])

    base_folder = Path(base_storage_path).resolve()
    project_slug = sanitize_folder_segment(project_name, fallback="Project")
    file_slug = build_short_title_slug(doc_title, fallback=project_slug) if (doc_title or "").strip() else project_slug
    date_str = (target_date or datetime.now().date()).strftime("%d-%m-%Y")

    project_folder = base_folder / project_slug
    date_folder = project_folder / date_str
    project_folder.mkdir(parents=True, exist_ok=True)
    date_folder.mkdir(parents=True, exist_ok=True)

    run_folder = date_folder
    if _folder_has_existing_generation(date_folder):
        counter = 2
        while True:
            candidate = date_folder / f"Generation_{counter:02d}"
            if not _folder_has_existing_generation(candidate):
                run_folder = candidate
                break
            counter += 1
        run_folder.mkdir(parents=True, exist_ok=True)

    article_dir = run_folder / "Article"
    ppt_dir = run_folder / "PPT"
    images_dir = run_folder / "Images"
    pdf_dir = run_folder / "PDF"
    video_dir = run_folder / "Video"
    source_dir = run_folder / "Source"
    metadata_dir = run_folder / "Metadata"

    for d in (article_dir, ppt_dir, images_dir, pdf_dir, video_dir, source_dir, metadata_dir):
        d.mkdir(parents=True, exist_ok=True)

    return GenerationFolderSet(
        base_folder=base_folder,
        project_folder=project_folder,
        date_folder=date_folder,
        run_folder=run_folder,
        article_dir=article_dir,
        ppt_dir=ppt_dir,
        images_dir=images_dir,
        pdf_dir=pdf_dir,
        video_dir=video_dir,
        source_dir=source_dir,
        metadata_dir=metadata_dir,
        article_file=article_dir / f"{file_slug}_Article.docx",
        ppt_file=ppt_dir / f"{file_slug}_Presentation.pptx",
        pdf_file=pdf_dir / f"{file_slug}_Article.pdf",
        video_file=video_dir / f"{file_slug}_Video.mp4",
        source_file=source_dir / "blog_content.txt",
        metadata_file=metadata_dir / "generation_metadata.json",
    )


def save_source_and_metadata(
    folder_set: GenerationFolderSet,
    *,
    blog_url: str,
    blog_title: str,
    blog_content: str,
    metadata: dict[str, Any],
) -> tuple[Path, Path]:
    """Persist Source/blog_content.txt and Metadata/generation_metadata.json."""
    source_text = f"Title: {blog_title}\nURL: {blog_url}\n\n{blog_content}".strip()
    folder_set.source_file.write_text(source_text, encoding="utf-8")
    folder_set.metadata_file.write_text(json.dumps(metadata, indent=2, default=str), encoding="utf-8")
    return folder_set.source_file, folder_set.metadata_file


def open_in_file_explorer(path_str: str, allowed_roots: list[Path], *, expect_dir: bool = True) -> Path:
    """Safely open a local folder or file in Windows Explorer after path-traversal checks."""
    raw = (path_str or "").strip()
    if not raw:
        raise SecurityValidationError("Target path cannot be empty.")

    target = ensure_path_within_roots(Path(raw), allowed_roots)
    if expect_dir:
        if target.is_file():
            target = target.parent
        if not target.exists() or not target.is_dir():
            raise FileNotFoundError(f"Folder does not exist: {target}")
    else:
        if not target.exists() or not target.is_file():
            raise FileNotFoundError(f"File does not exist: {target}")

    if sys.platform.startswith("win"):
        os.startfile(str(target))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(target)])
    else:
        subprocess.Popen(["xdg-open", str(target)])
    return target
