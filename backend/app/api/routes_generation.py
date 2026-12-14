from __future__ import annotations

import io
import json
import shutil
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy.orm import Session

from backend.app.core.security import SecurityValidationError, ensure_path_within_roots, validate_external_url
from backend.app.database.session import get_db
from backend.app.models.entities import (
    AIProviderSetting,
    BlogSource,
    GeneratedDocument,
    GeneratedImage,
    GenerationJob,
    PptGenerationHistory,
    Project,
)
from backend.app.schemas.schemas import (
    ApproveAndExportRequest,
    BlogSourceOut,
    ExtractBlogRequest,
    GeneratedDocumentOut,
    GeneratedImageOut,
    GenerationJobOut,
    ManualBlogRequest,
    QualityCheckResult,
    RetryFormatRequest,
    StartArticleDraftRequest,
    StructuredArticle,
)
from backend.app.services.ai.provider import AIProviderError, MissingAPIKeyError, get_ai_provider
from backend.app.services.article.docx_generator import generate_article_docx
from backend.app.services.article.generator import article_to_plain_summary, generate_structured_article
from backend.app.services.article.offline_builder import (
    build_offline_article_draft,
    build_offline_ppt_structure,
    prepare_offline_images,
)
from backend.app.services.article.quality import evaluate_article_quality
from backend.app.services.extraction.extractor import BlogExtractionError, extract_blog_from_url
from backend.app.services.firebase.firebase_service import sync_job_to_firebase
from backend.app.services.image.generator import generate_and_save_images, generate_image_prompts
from backend.app.services.pdf.generator import generate_article_pdf
from backend.app.services.powerpoint.generator import build_presentation_pptx, generate_ppt_structure
from backend.app.services.powerpoint.templates import pattern_to_render_dict, select_pattern_for_project
from backend.app.services.prompts.prompt_service import (
    build_prompt_variables,
    render_prompt_placeholders,
    resolve_prompt_template,
)
from backend.app.services.video.generator import (
    download_related_youtube_video,
    generate_video_from_ppt_data,
)
from backend.app.services.storage.folder_manager import (
    StorageUnavailableError,
    build_short_title_slug,
    prepare_generation_folders,
    save_source_and_metadata,
)


router = APIRouter(prefix="/api", tags=["Extraction & Generation"])


def _safe_json_loads(raw: str, default: Any) -> Any:
    try:
        return json.loads(raw) if raw else default
    except Exception:
        return default


def serialize_blog_source(src: BlogSource) -> BlogSourceOut:
    return BlogSourceOut(
        id=src.id,
        project_id=src.project_id,
        blog_url=src.blog_url,
        canonical_url=src.canonical_url,
        extracted_title=src.extracted_title,
        extracted_topic=src.extracted_topic,
        extracted_content=src.extracted_content,
        headings=_safe_json_loads(src.headings_json, []),
        images=_safe_json_loads(src.images_json, []),
        keywords=_safe_json_loads(src.keywords_json, []),
        inferred_audience=src.inferred_audience,
        inferred_industry=src.inferred_industry,
        extraction_status=src.extraction_status,
        extraction_error=src.extraction_error,
        is_manual_entry=src.is_manual_entry,
        created_at=src.created_at,
    )


def serialize_job(job: GenerationJob) -> GenerationJobOut:
    return GenerationJobOut(
        id=job.id,
        project_id=job.project_id,
        project_name=job.project.name if job.project else "Unknown",
        blog_source_id=job.blog_source_id,
        blog_title=job.blog_title,
        blog_url=job.blog_url,
        website_url=job.website_url,
        primary_keyword=job.primary_keyword,
        secondary_keywords=_safe_json_loads(job.secondary_keywords_json, []),
        target_audience=job.target_audience,
        selected_formats=_safe_json_loads(job.selected_formats_json, []),
        approved_article=_safe_json_loads(job.approved_article_json, None),
        quality_report=_safe_json_loads(job.quality_report_json, None),
        ppt_structure=_safe_json_loads(job.ppt_structure_json, None),
        article_status=job.article_status,
        ppt_status=job.ppt_status,
        image_status=job.image_status,
        pdf_status=job.pdf_status,
        video_status=getattr(job, "video_status", "skipped"),
        overall_status=job.overall_status,
        output_base_folder=job.output_base_folder,
        output_date_folder=job.output_date_folder,
        error_message=job.error_message,
        documents=[GeneratedDocumentOut.model_validate(d) for d in job.documents],
        images=[
            GeneratedImageOut(
                id=im.id,
                image_index=im.image_index,
                file_name=im.file_name,
                file_path=im.file_path,
                preview_url=f"/api/generation/images/{im.id}" if im.status == "completed" else "",
                prompt_used=im.prompt_used,
                alt_text=im.alt_text,
                status=im.status,
                error_message=im.error_message,
            )
            for im in job.images
        ],
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


# ---------- Extraction Endpoints ----------
@router.post("/extraction/extract", response_model=BlogSourceOut)
async def extract_blog(payload: ExtractBlogRequest, db: Session = Depends(get_db)) -> BlogSourceOut:
    project = db.query(Project).filter(Project.id == payload.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Selected project not found.")

    try:
        parsed = await extract_blog_from_url(payload.blog_url)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except BlogExtractionError as exc:
        # Record failed extraction cleanly without inventing content
        src = BlogSource(
            project_id=project.id,
            blog_url=payload.blog_url.strip(),
            canonical_url="",
            extracted_title="",
            extracted_topic="",
            extracted_content="",
            extraction_status="failed",
            extraction_error=str(exc),
            is_manual_entry=False,
        )
        db.add(src)
        db.commit()
        db.refresh(src)
        raise HTTPException(status_code=422, detail={"message": str(exc), "blog_source_id": src.id}) from exc

    src = BlogSource(
        project_id=project.id,
        blog_url=parsed["blog_url"],
        canonical_url=parsed["canonical_url"],
        extracted_title=parsed["extracted_title"],
        extracted_topic=parsed["extracted_topic"],
        extracted_content=parsed["extracted_content"],
        headings_json=json.dumps(parsed["headings"]),
        images_json=json.dumps(parsed["images"]),
        keywords_json=json.dumps(parsed["keywords"]),
        internal_links_json=json.dumps(parsed.get("internal_links", [])),
        inferred_audience=parsed.get("inferred_audience") or project.target_audience,
        inferred_industry=parsed.get("inferred_industry") or "",
        extraction_status="completed",
        extraction_error="",
        is_manual_entry=False,
    )
    db.add(src)
    db.commit()
    db.refresh(src)
    return serialize_blog_source(src)


@router.post("/extraction/manual", response_model=BlogSourceOut)
def create_manual_blog_source(payload: ManualBlogRequest, db: Session = Depends(get_db)) -> BlogSourceOut:
    project = db.query(Project).filter(Project.id == payload.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Selected project not found.")

    blog_url = payload.blog_url.strip() or project.website_url
    try:
        blog_url = validate_external_url(blog_url, resolve_dns=False)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    kws = [k.strip() for k in payload.secondary_keywords if k.strip()]
    if payload.primary_keyword.strip() and payload.primary_keyword.strip() not in kws:
        kws.insert(0, payload.primary_keyword.strip())

    src = BlogSource(
        project_id=project.id,
        blog_url=blog_url,
        canonical_url=blog_url,
        extracted_title=payload.blog_title.strip(),
        extracted_topic=(payload.blog_topic or payload.blog_title).strip(),
        extracted_content=payload.blog_content.strip(),
        headings_json="[]",
        images_json="[]",
        keywords_json=json.dumps(kws),
        inferred_audience=payload.target_audience.strip() or project.target_audience,
        inferred_industry="",
        extraction_status="completed",
        extraction_error="",
        is_manual_entry=True,
    )
    db.add(src)
    db.commit()
    db.refresh(src)
    return serialize_blog_source(src)


# ---------- Draft & Quality Endpoints ----------
@router.post("/generation/draft", response_model=GenerationJobOut)
def create_article_draft(payload: StartArticleDraftRequest, db: Session = Depends(get_db)) -> GenerationJobOut:
    project = db.query(Project).filter(Project.id == payload.project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    src = db.query(BlogSource).filter(BlogSource.id == payload.blog_source_id).first()
    if not src:
        raise HTTPException(status_code=404, detail="Blog source not found.")

    selected_formats = [f.lower() for f in payload.selected_formats if f.lower() in {"article", "ppt", "image", "pdf", "video"}]
    if not selected_formats:
        raise HTTPException(status_code=400, detail="Select at least one output format (Article, PPT, Image, PDF, or Video).")

    # Enforce PDF dependency rule: PDF converts the approved article, so ensure article exists
    effective_blog_title = (payload.blog_title or src.extracted_title or "Untitled Topic").strip()
    effective_blog_content = (payload.blog_content or src.extracted_content or "").strip()
    if not effective_blog_content:
        raise HTTPException(status_code=400, detail="Blog content is empty. Extract a URL or enter content manually.")

    # Update edited source fields if changed
    if payload.blog_title:
        src.extracted_title = payload.blog_title.strip()
    if payload.blog_topic:
        src.extracted_topic = payload.blog_topic.strip()
    if payload.blog_content:
        src.extracted_content = payload.blog_content.strip()

    primary_kw = payload.primary_keyword.strip()
    if not primary_kw:
        src_kws = _safe_json_loads(src.keywords_json, [])
        primary_kw = src_kws[0] if src_kws else effective_blog_title.split()[0]

    sec_kws = [k.strip() for k in payload.secondary_keywords if k.strip()]
    target_audience = (payload.target_audience or src.inferred_audience or project.target_audience).strip()
    website_url = (payload.website_url or project.website_url).strip()

    setting = db.query(AIProviderSetting).first()
    word_min = setting.default_word_count_min if setting else 350
    word_max = setting.default_word_count_max if setting else 400

    if not payload.use_ai:
        src_headings = _safe_json_loads(src.headings_json, [])
        article = build_offline_article_draft(
            project_name=project.name,
            blog_title=effective_blog_title,
            blog_content=effective_blog_content,
            headings=src_headings,
            primary_keyword=primary_kw,
            secondary_keywords=sec_kws,
            target_audience=target_audience,
            cta_text=project.cta_text,
        )
    else:
        try:
            ai_provider = get_ai_provider(db)
            article_tpl = resolve_prompt_template(
                db, "article", project_id=project.id, explicit_prompt_id=payload.article_prompt_id
            )
            vars_map = build_prompt_variables(
                project,
                blog_url=src.blog_url,
                blog_title=effective_blog_title,
                blog_content=effective_blog_content,
                primary_keyword=primary_kw,
                secondary_keywords=", ".join(sec_kws),
                target_audience=target_audience,
                cta_text=project.cta_text,
            )
            rendered_prompt = render_prompt_placeholders(article_tpl.content, vars_map)
            article = generate_structured_article(
                ai_provider,
                rendered_prompt,
                fallback_keyword=primary_kw,
                fallback_cta=project.cta_text,
            )
        except (MissingAPIKeyError, AIProviderError):
            src_headings = _safe_json_loads(src.headings_json, [])
            article = build_offline_article_draft(
                project_name=project.name,
                blog_title=effective_blog_title,
                blog_content=effective_blog_content,
                headings=src_headings,
                primary_keyword=primary_kw,
                secondary_keywords=sec_kws,
                target_audience=target_audience,
                cta_text=project.cta_text,
            )

    quality = evaluate_article_quality(
        article,
        primary_keyword=primary_kw,
        source_text=effective_blog_content,
        word_min=word_min,
        word_max=word_max,
    )

    job = GenerationJob(
        project_id=project.id,
        blog_source_id=src.id,
        blog_title=effective_blog_title,
        blog_url=src.blog_url,
        website_url=website_url,
        primary_keyword=primary_kw,
        secondary_keywords_json=json.dumps(sec_kws),
        target_audience=target_audience,
        selected_formats_json=json.dumps(selected_formats),
        approved_article_json=article.model_dump_json(),
        quality_report_json=quality.model_dump_json(),
        article_status="pending" if "article" in selected_formats else "skipped",
        ppt_status="pending" if "ppt" in selected_formats else "skipped",
        image_status="pending" if "image" in selected_formats else "skipped",
        pdf_status="pending" if "pdf" in selected_formats else "skipped",
        video_status="pending" if "video" in selected_formats else "skipped",
        overall_status="processing",
        error_message="",
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return serialize_job(job)


@router.post("/generation/quality-check", response_model=QualityCheckResult)
def run_quality_check(
    article: StructuredArticle,
    primary_keyword: str = Query(""),
    source_text: str = Query(""),
    db: Session = Depends(get_db),
) -> QualityCheckResult:
    setting = db.query(AIProviderSetting).first()
    return evaluate_article_quality(
        article,
        primary_keyword=primary_keyword,
        source_text=source_text,
        word_min=setting.default_word_count_min if setting else 350,
        word_max=setting.default_word_count_max if setting else 400,
    )


def _upsert_document_record(
    db: Session,
    job: GenerationJob,
    doc_type: str,
    file_path: Path,
    status_val: str,
    error_message: str = "",
) -> None:
    existing = (
        db.query(GeneratedDocument)
        .filter(GeneratedDocument.job_id == job.id, GeneratedDocument.doc_type == doc_type)
        .first()
    )
    size_bytes = file_path.stat().st_size if file_path.exists() else 0
    if existing:
        existing.file_name = file_path.name
        existing.file_path = str(file_path)
        existing.status = status_val
        existing.error_message = error_message
        existing.file_size_bytes = size_bytes
    else:
        db.add(
            GeneratedDocument(
                job_id=job.id,
                doc_type=doc_type,
                file_name=file_path.name,
                file_path=str(file_path),
                status=status_val,
                error_message=error_message,
                file_size_bytes=size_bytes,
            )
        )


def _execute_export_formats(
    db: Session,
    job: GenerationJob,
    formats_to_run: list[str],
    *,
    ppt_prompt_id: Optional[int] = None,
    image_prompt_id: Optional[int] = None,
    use_ai: bool = True,
    video_source: str = "ppt",
    youtube_url: str = "",
) -> GenerationJob:
    """Execute image, DOCX, PPTX, and PDF exports independently so one failure never erases others."""
    project = job.project
    src = job.blog_source
    setting = db.query(AIProviderSetting).first()
    base_storage = setting.default_storage_path if setting else r"D:\Backlink_Content"
    image_count = setting.default_image_count if setting else 3

    article_dict = _safe_json_loads(job.approved_article_json, {})
    article = StructuredArticle(**article_dict)

    short_title = (article.seo_title or article.h1 or job.blog_title or project.name).strip()
    # Prepare folders if not yet assigned
    if job.output_date_folder and Path(job.output_date_folder).exists():
        run_root = Path(job.output_date_folder)
        from backend.app.core.security import sanitize_folder_segment
        from backend.app.services.storage.folder_manager import GenerationFolderSet

        slug = build_short_title_slug(short_title, fallback=sanitize_folder_segment(project.name, fallback="Project"))
        folder_set = GenerationFolderSet(
            base_folder=Path(job.output_base_folder or base_storage),
            project_folder=run_root.parent if run_root.name.startswith("Generation_") else run_root.parent,
            date_folder=run_root.parent if run_root.name.startswith("Generation_") else run_root,
            run_folder=run_root,
            article_dir=run_root / "Article",
            ppt_dir=run_root / "PPT",
            images_dir=run_root / "Images",
            pdf_dir=run_root / "PDF",
            video_dir=run_root / "Video",
            source_dir=run_root / "Source",
            metadata_dir=run_root / "Metadata",
            article_file=run_root / "Article" / f"{slug}_Article.docx",
            ppt_file=run_root / "PPT" / f"{slug}_Presentation.pptx",
            pdf_file=run_root / "PDF" / f"{slug}_Article.pdf",
            video_file=run_root / "Video" / f"{slug}_Video.mp4",
            source_file=run_root / "Source" / "blog_content.txt",
            metadata_file=run_root / "Metadata" / "generation_metadata.json",
        )
        for d in (
            folder_set.article_dir,
            folder_set.ppt_dir,
            folder_set.images_dir,
            folder_set.pdf_dir,
            folder_set.video_dir,
            folder_set.source_dir,
            folder_set.metadata_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)
    else:
        try:
            folder_set = prepare_generation_folders(base_storage, project.name, doc_title=short_title)
        except StorageUnavailableError as exc:
            # Production cloud fallback if a local drive path (e.g. D:\) is unavailable
            fallback_storage = str(Path(tempfile.gettempdir()) / "Backlink_Content")
            try:
                folder_set = prepare_generation_folders(fallback_storage, project.name, doc_title=short_title)
            except StorageUnavailableError:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
        job.output_base_folder = str(folder_set.base_folder)
        job.output_date_folder = str(folder_set.run_folder)

    branding = project.branding
    primary_color = branding.primary_color if branding else "#2563EB"
    secondary_color = branding.secondary_color if branding else "#0F172A"
    accent_color = branding.accent_color if branding else "#10B981"
    logo_path = Path(branding.logo_path) if branding and branding.logo_path else None
    if branding and branding.logo_data_b64 and (not logo_path or not logo_path.exists()):
        import base64
        from backend.app.core.config import LOGOS_DIR

        LOGOS_DIR.mkdir(parents=True, exist_ok=True)
        restored = LOGOS_DIR / (logo_path.name if logo_path else f"project_{project.id}.png")
        restored.write_bytes(base64.b64decode(branding.logo_data_b64))
        logo_path = restored

    ai_provider = None
    if use_ai and any(f in formats_to_run for f in ("image", "ppt")):
        try:
            ai_provider = get_ai_provider(db)
        except MissingAPIKeyError:
            # Automatically fall back to offline image/PPT generation when no AI key is configured
            ai_provider = None

    # 1. IMAGES (Always prefer actual images from the blog URL when available)
    if "image" in formats_to_run:
        src_images = _safe_json_loads(src.images_json, []) if src else []
        if not use_ai or src_images or ai_provider is None:
            try:
                job.image_status = "processing"
                db.commit()
                db.query(GeneratedImage).filter(GeneratedImage.job_id == job.id).delete()
                img_results = prepare_offline_images(
                    folder_set.images_dir,
                    source_image_urls=src_images,
                    image_count=image_count,
                    topic=job.blog_title,
                    blog_url=job.blog_url,
                    website_url=job.website_url,
                    logo_path=logo_path,
                    primary_color=primary_color,
                    secondary_color=secondary_color,
                    accent_color=accent_color,
                )
                for res in img_results:
                    db.add(GeneratedImage(job_id=job.id, **res))
                job.image_status = "completed"
            except Exception as exc:
                job.image_status = "failed"
                job.error_message = f"Offline image preparation failed: {exc}"
            db.commit()
            db.refresh(job)
        elif ai_provider is None:
            job.image_status = "failed"
        else:
            try:
                job.image_status = "processing"
                db.commit()
                img_tpl = resolve_prompt_template(
                    db, "image", project_id=project.id, explicit_prompt_id=image_prompt_id
                )
                vars_map = build_prompt_variables(
                    project,
                    blog_url=job.blog_url,
                    blog_title=job.blog_title,
                    primary_keyword=job.primary_keyword,
                    target_audience=job.target_audience,
                    approved_article=article_to_plain_summary(article),
                    image_count=image_count,
                )
                rendered_img_prompt = render_prompt_placeholders(img_tpl.content, vars_map)
                prompts_list = generate_image_prompts(
                    ai_provider,
                    rendered_img_prompt,
                    image_count=image_count,
                    fallback_topic=job.blog_title,
                )
                # Clear prior failed image rows before saving fresh batch
                db.query(GeneratedImage).filter(GeneratedImage.job_id == job.id).delete()
                img_results = generate_and_save_images(
                    ai_provider,
                    prompts_list,
                    folder_set.images_dir,
                    image_format="PNG",
                    logo_path=logo_path,
                    website_url=job.website_url,
                    primary_color=primary_color,
                )
                for res in img_results:
                    db.add(GeneratedImage(job_id=job.id, **res))

                completed_imgs = [r for r in img_results if r["status"] == "completed"]
                if len(completed_imgs) == len(img_results) and len(completed_imgs) > 0:
                    job.image_status = "completed"
                elif len(completed_imgs) > 0:
                    job.image_status = "completed"
                    job.error_message = "Some images failed to generate; partial set saved."
                else:
                    job.image_status = "failed"
                    job.error_message = img_results[0]["error_message"] if img_results else "Image generation failed."
            except Exception as exc:
                job.image_status = "failed"
                job.error_message = f"Image generation failed: {exc}"
            db.commit()
            db.refresh(job)

    valid_image_paths = [
        Path(im.file_path)
        for im in sorted(job.images, key=lambda x: x.image_index)
        if im.status == "completed" and Path(im.file_path).exists()
    ]

    internal_links = _safe_json_loads(src.internal_links_json, []) if src else []
    seen_il = {item.get("url", "").rstrip("/") for item in internal_links if item.get("url")}
    for other_src in (
        db.query(BlogSource)
        .filter(BlogSource.project_id == project.id, BlogSource.id != (src.id if src else -1))
        .order_by(BlogSource.id.desc())
        .limit(5)
        .all()
    ):
        u = (other_src.blog_url or "").strip()
        if u and u.rstrip("/") not in seen_il and u.rstrip("/") != job.blog_url.rstrip("/"):
            seen_il.add(u.rstrip("/"))
            internal_links.append({"url": u, "text": other_src.extracted_title or u})
        if len(internal_links) >= 5:
            break

    # 2. ARTICLE DOCX
    if "article" in formats_to_run:
        try:
            job.article_status = "processing"
            out_docx = generate_article_docx(
                article,
                folder_set.article_file,
                project_name=project.name,
                website_url=job.website_url,
                blog_url=job.blog_url,
                primary_color=primary_color,
                secondary_color=secondary_color,
                logo_path=logo_path,
                image_paths=valid_image_paths,
                internal_links=internal_links,
            )
            _upsert_document_record(db, job, "article", out_docx, "completed")
            job.article_status = "completed"
        except Exception as exc:
            job.article_status = "failed"
            _upsert_document_record(db, job, "article", folder_set.article_file, "failed", str(exc))
            job.error_message = f"Article DOCX failed: {exc}"
        db.commit()

    # 3. POWERPOINT PPTX (Generated from approved article content)
    if "ppt" in formats_to_run:
        try:
            job.ppt_status = "processing"
            if not use_ai or ai_provider is None:
                ppt_structure = build_offline_ppt_structure(article, fallback_cta=project.cta_text)
            else:
                ppt_tpl = resolve_prompt_template(
                    db, "ppt", project_id=project.id, explicit_prompt_id=ppt_prompt_id
                )
                vars_map = build_prompt_variables(
                    project,
                    blog_url=job.blog_url,
                    blog_title=job.blog_title,
                    primary_keyword=job.primary_keyword,
                    target_audience=job.target_audience,
                    cta_text=project.cta_text,
                    approved_article=article_to_plain_summary(article),
                )
                rendered_ppt_prompt = render_prompt_placeholders(ppt_tpl.content, vars_map)
                ppt_structure = generate_ppt_structure(ai_provider, rendered_ppt_prompt)
            job.ppt_structure_json = json.dumps(ppt_structure)

            chosen_pattern = select_pattern_for_project(db, project)
            tpl_render_cfg = pattern_to_render_dict(chosen_pattern)
            out_pptx = build_presentation_pptx(
                ppt_structure,
                folder_set.ppt_file,
                project_name=project.name,
                website_url=job.website_url,
                blog_url=job.blog_url,
                primary_color=primary_color,
                secondary_color=secondary_color,
                accent_color=accent_color,
                logo_path=logo_path,
                image_paths=valid_image_paths,
                template_config=tpl_render_cfg,
            )
            db.add(
                PptGenerationHistory(
                    project_id=project.id,
                    template_id=chosen_pattern["id"],
                    job_id=job.id,
                    generated_file=str(out_pptx),
                )
            )
            _upsert_document_record(db, job, "ppt", out_pptx, "completed")
            job.ppt_status = "completed"
        except Exception as exc:
            job.ppt_status = "failed"
            _upsert_document_record(db, job, "ppt", folder_set.ppt_file, "failed", str(exc))
            job.error_message = f"PPT generation failed: {exc}"
        db.commit()

    # 4. PDF (Direct conversion of the exact approved article — NO separate AI prompt)
    if "pdf" in formats_to_run:
        try:
            job.pdf_status = "processing"
            out_pdf = generate_article_pdf(
                article,
                folder_set.pdf_file,
                project_name=project.name,
                website_url=job.website_url,
                blog_url=job.blog_url,
                primary_color=primary_color,
                secondary_color=secondary_color,
                logo_path=logo_path,
                image_paths=valid_image_paths,
                internal_links=internal_links,
            )
            _upsert_document_record(db, job, "pdf", out_pdf, "completed")
            job.pdf_status = "completed"
        except Exception as exc:
            job.pdf_status = "failed"
            _upsert_document_record(db, job, "pdf", folder_set.pdf_file, "failed", str(exc))
            job.error_message = f"PDF conversion failed: {exc}"
        db.commit()

    # 4.5 VIDEO (Convert 5-slide PPT to MP4 OR download YouTube video / channel match)
    if "video" in formats_to_run:
        try:
            job.video_status = "processing"
            clean_yt = (youtube_url or "").strip()
            if video_source == "youtube" or clean_yt:
                yt_query = f"{job.primary_keyword} {job.blog_title}".strip()
                yt_res = download_related_youtube_video(
                    yt_query,
                    folder_set.video_dir,
                    slug,
                    youtube_url=clean_yt,
                )
                out_vid = Path(yt_res["file_path"])
            else:
                ppt_data_for_vid = _safe_json_loads(job.ppt_structure_json, {})
                if not ppt_data_for_vid or "slide_1" not in ppt_data_for_vid:
                    ppt_data_for_vid = build_offline_ppt_structure(article, fallback_cta=project.cta_text)
                out_vid = generate_video_from_ppt_data(
                    ppt_data_for_vid,
                    folder_set.video_file,
                    project_name=project.name,
                    website_url=job.website_url,
                    blog_url=job.blog_url,
                    primary_color=primary_color,
                    secondary_color=secondary_color,
                    accent_color=accent_color,
                    logo_path=logo_path,
                    image_paths=valid_image_paths,
                )
            _upsert_document_record(db, job, "video", out_vid, "completed")
            job.video_status = "completed"
        except Exception as exc:
            job.video_status = "failed"
            _upsert_document_record(db, job, "video", folder_set.video_file, "failed", str(exc))
            job.error_message = f"Video generation failed: {exc}"
        db.commit()

    # 5. Compute overall status
    selected = _safe_json_loads(job.selected_formats_json, [])
    status_map = {
        "article": job.article_status,
        "ppt": job.ppt_status,
        "image": job.image_status,
        "pdf": job.pdf_status,
        "video": job.video_status,
    }
    active_statuses = [status_map[f] for f in selected if f in status_map]
    if active_statuses and all(s == "completed" for s in active_statuses):
        job.overall_status = "completed"
        job.error_message = ""
    elif any(s == "failed" for s in active_statuses):
        job.overall_status = "failed"
    else:
        job.overall_status = "completed"

    # 6. Save Source & Metadata files
    metadata_payload = {
        "job_id": job.id,
        "project_name": project.name,
        "website_url": job.website_url,
        "blog_url": job.blog_url,
        "blog_title": job.blog_title,
        "primary_keyword": job.primary_keyword,
        "secondary_keywords": _safe_json_loads(job.secondary_keywords_json, []),
        "target_audience": job.target_audience,
        "selected_formats": selected,
        "statuses": status_map,
        "overall_status": job.overall_status,
        "output_folder": str(folder_set.run_folder),
        "generated_at": datetime.now().isoformat(),
        "quality_report": _safe_json_loads(job.quality_report_json, {}),
    }
    src_file, meta_file = save_source_and_metadata(
        folder_set,
        blog_url=job.blog_url,
        blog_title=job.blog_title,
        blog_content=src.extracted_content if src else "",
        metadata=metadata_payload,
    )
    _upsert_document_record(db, job, "source", src_file, "completed")
    _upsert_document_record(db, job, "metadata", meta_file, "completed")

    db.commit()
    db.refresh(job)
    return job


@router.post("/generation/{job_id}/export", response_model=GenerationJobOut)
def approve_and_export(
    job_id: int,
    payload: ApproveAndExportRequest,
    db: Session = Depends(get_db),
) -> GenerationJobOut:
    job = db.query(GenerationJob).filter(GenerationJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Generation job not found.")

    if payload.selected_formats is not None:
        valid_fmts = [f.lower() for f in payload.selected_formats if f.lower() in {"article", "ppt", "image", "pdf", "video"}]
        if not valid_fmts:
            raise HTTPException(status_code=400, detail="Select at least one output format.")
        job.selected_formats_json = json.dumps(valid_fmts)
        for fmt in ("article", "ppt", "image", "pdf", "video"):
            if fmt not in valid_fmts:
                setattr(job, f"{fmt}_status", "skipped")

    setting = db.query(AIProviderSetting).first()
    quality = evaluate_article_quality(
        payload.article,
        primary_keyword=job.primary_keyword,
        source_text=job.blog_source.extracted_content if job.blog_source else "",
        word_min=setting.default_word_count_min if setting else 350,
        word_max=setting.default_word_count_max if setting else 400,
    )
    job.approved_article_json = payload.article.model_dump_json()
    job.quality_report_json = quality.model_dump_json()
    job.overall_status = "processing"
    db.commit()

    selected = _safe_json_loads(job.selected_formats_json, [])
    updated = _execute_export_formats(
        db,
        job,
        selected,
        ppt_prompt_id=payload.ppt_prompt_id,
        image_prompt_id=payload.image_prompt_id,
        use_ai=payload.use_ai,
        video_source=payload.video_source,
        youtube_url=payload.youtube_url,
    )
    sync_job_to_firebase(db, updated)
    return serialize_job(updated)


@router.post("/generation/{job_id}/retry", response_model=GenerationJobOut)
def retry_generation_formats(
    job_id: int,
    payload: RetryFormatRequest,
    db: Session = Depends(get_db),
) -> GenerationJobOut:
    job = db.query(GenerationJob).filter(GenerationJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Generation job not found.")

    formats = [f.lower() for f in payload.formats if f.lower() in {"article", "ppt", "image", "pdf", "video"}]
    if not formats:
        raise HTTPException(status_code=400, detail="Specify at least one valid format to retry.")

    updated = _execute_export_formats(db, job, formats, use_ai=payload.use_ai, video_source=payload.video_source)
    sync_job_to_firebase(db, updated)
    return serialize_job(updated)


# ---------- History & Document Management ----------
@router.get("/generation/jobs", response_model=list[GenerationJobOut])
def list_generation_jobs(
    project_id: Optional[int] = Query(None),
    date_str: Optional[str] = Query(None),
    doc_type: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
) -> list[GenerationJobOut]:
    query = db.query(GenerationJob).order_by(GenerationJob.created_at.desc())
    if project_id is not None:
        query = query.filter(GenerationJob.project_id == project_id)
    if status_filter:
        query = query.filter(GenerationJob.overall_status == status_filter.lower())
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            (GenerationJob.blog_title.ilike(term)) | (GenerationJob.blog_url.ilike(term))
        )

    jobs = query.all()
    if date_str:
        jobs = [j for j in jobs if j.created_at.strftime("%Y-%m-%d") == date_str or j.created_at.strftime("%d-%m-%Y") == date_str]
    if doc_type:
        dt = doc_type.lower()
        jobs = [j for j in jobs if dt in _safe_json_loads(j.selected_formats_json, [])]

    return [serialize_job(j) for j in jobs]


@router.get("/generation/jobs/{job_id}", response_model=GenerationJobOut)
def get_generation_job(job_id: int, db: Session = Depends(get_db)) -> GenerationJobOut:
    job = db.query(GenerationJob).filter(GenerationJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Generation job not found.")
    return serialize_job(job)


@router.delete("/generation/jobs/{job_id}")
def delete_generation_job(
    job_id: int,
    delete_files: bool = Query(False),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    job = db.query(GenerationJob).filter(GenerationJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Generation job not found.")

    if delete_files and job.output_date_folder and job.output_base_folder:
        try:
            target_dir = ensure_path_within_roots(
                Path(job.output_date_folder),
                [Path(job.output_base_folder)],
            )
            if target_dir.exists() and target_dir.is_dir():
                shutil.rmtree(target_dir, ignore_errors=True)
        except SecurityValidationError:
            pass

    db.delete(job)
    db.commit()
    return {"message": f"Generation record #{job_id} deleted."}


@router.get("/generation/images/{image_id}")
def serve_generated_image(image_id: int, db: Session = Depends(get_db)) -> FileResponse:
    img = db.query(GeneratedImage).filter(GeneratedImage.id == image_id).first()
    if not img or not img.file_path:
        raise HTTPException(status_code=404, detail="Generated image not found.")
    path = Path(img.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Image file not found on disk.")
    return FileResponse(str(path))


def _resolve_job_download_path(db: Session, job: Optional[GenerationJob], raw_path: str) -> Path:
    setting = db.query(AIProviderSetting).first()
    roots = [Path(setting.default_storage_path) if setting else Path(r"D:\Backlink_Content")]
    if job and job.output_base_folder:
        roots.append(Path(job.output_base_folder))
    return ensure_path_within_roots(Path(raw_path), roots)


@router.get("/generation/documents/{doc_id}/download")
def download_generated_document(doc_id: int, db: Session = Depends(get_db)) -> FileResponse:
    doc = db.query(GeneratedDocument).filter(GeneratedDocument.id == doc_id).first()
    if not doc or doc.status != "completed" or not doc.file_path:
        raise HTTPException(status_code=404, detail="Generated document is not available for download.")
    try:
        resolved = _resolve_job_download_path(db, doc.job, doc.file_path)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not resolved.exists() or not resolved.is_file():
        raise HTTPException(status_code=404, detail="Document file not found on disk.")
    return FileResponse(
        path=str(resolved),
        filename=doc.file_name,
        media_type="application/octet-stream",
    )


@router.get("/generation/images/{image_id}/download")
def download_generated_image(image_id: int, db: Session = Depends(get_db)) -> FileResponse:
    img = db.query(GeneratedImage).filter(GeneratedImage.id == image_id).first()
    if not img or img.status != "completed" or not img.file_path:
        raise HTTPException(status_code=404, detail="Generated image is not available for download.")
    try:
        resolved = _resolve_job_download_path(db, img.job, img.file_path)
    except SecurityValidationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if not resolved.exists() or not resolved.is_file():
        raise HTTPException(status_code=404, detail="Image file not found on disk.")
    return FileResponse(
        path=str(resolved),
        filename=img.file_name,
        media_type="application/octet-stream",
    )


@router.get("/generation/jobs/{job_id}/download-all")
def download_all_job_files(job_id: int, db: Session = Depends(get_db)) -> StreamingResponse:
    """Package all completed documents and images for a generation job into a single ZIP download."""
    job = db.query(GenerationJob).filter(GenerationJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Generation job not found.")

    buf = io.BytesIO()
    added = 0
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for doc in job.documents:
            if doc.status == "completed" and doc.file_path:
                try:
                    resolved = _resolve_job_download_path(db, job, doc.file_path)
                    if resolved.exists() and resolved.is_file():
                        zf.write(resolved, arcname=f"{doc.doc_type.upper()}/{doc.file_name}")
                        added += 1
                except SecurityValidationError:
                    continue
        for im in job.images:
            if im.status == "completed" and im.file_path:
                try:
                    resolved = _resolve_job_download_path(db, job, im.file_path)
                    if resolved.exists() and resolved.is_file():
                        zf.write(resolved, arcname=f"Images/{im.file_name}")
                        added += 1
                except SecurityValidationError:
                    continue
        if job.output_date_folder:
            for extra_name in ("image_links.txt", "image_links.html"):
                extra_path = Path(job.output_date_folder) / "Images" / extra_name
                if extra_path.exists() and extra_path.is_file():
                    zf.write(extra_path, arcname=f"Images/{extra_name}")
                    added += 1

    if added == 0:
        raise HTTPException(status_code=404, detail="No generated files are available to download for this job.")

    buf.seek(0)
    title_for_zip = job.blog_title or (job.project.name if job.project else "Backlink")
    slug = build_short_title_slug(title_for_zip, fallback="Backlink")
    zip_name = f"{slug}_Documents.zip"
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{zip_name}"'},
    )
