from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.database.session import Base


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    folder_slug: Mapped[str] = mapped_column(String(120), nullable=False)
    website_url: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    default_keywords: Mapped[str] = mapped_column(Text, default="", nullable=False)
    target_audience: Mapped[str] = mapped_column(Text, default="", nullable=False)
    cta_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    ai_writing_instructions: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    branding: Mapped[Optional["ProjectBranding"]] = relationship(
        "ProjectBranding",
        back_populates="project",
        uselist=False,
        cascade="all, delete-orphan",
    )
    prompts: Mapped[list["PromptTemplate"]] = relationship(
        "PromptTemplate",
        back_populates="project",
        cascade="all, delete-orphan",
    )
    blog_sources: Mapped[list["BlogSource"]] = relationship(
        "BlogSource",
        back_populates="project",
        cascade="all, delete-orphan",
    )
    generation_jobs: Mapped[list["GenerationJob"]] = relationship(
        "GenerationJob",
        back_populates="project",
        cascade="all, delete-orphan",
    )


class ProjectBranding(Base):
    __tablename__ = "project_brandings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    logo_path: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    primary_color: Mapped[str] = mapped_column(String(16), default="#2563EB", nullable=False)
    secondary_color: Mapped[str] = mapped_column(String(16), default="#0F172A", nullable=False)
    accent_color: Mapped[str] = mapped_column(String(16), default="#10B981", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    project: Mapped["Project"] = relationship("Project", back_populates="branding")


class PromptTemplate(Base):
    __tablename__ = "prompt_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    prompt_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # article | ppt | image
    content: Mapped[str] = mapped_column(Text, nullable=False)
    default_content: Mapped[str] = mapped_column(Text, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    project_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=True, index=True
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    project: Mapped[Optional["Project"]] = relationship("Project", back_populates="prompts")
    versions: Mapped[list["PromptVersion"]] = relationship(
        "PromptVersion",
        back_populates="template",
        cascade="all, delete-orphan",
        order_by="desc(PromptVersion.version_number)",
    )


class PromptVersion(Base):
    __tablename__ = "prompt_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    template_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("prompt_templates.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    change_note: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    template: Mapped["PromptTemplate"] = relationship("PromptTemplate", back_populates="versions")


class BlogSource(Base):
    __tablename__ = "blog_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    blog_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    canonical_url: Mapped[str] = mapped_column(String(1000), default="", nullable=False)
    extracted_title: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    extracted_topic: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    extracted_content: Mapped[str] = mapped_column(Text, default="", nullable=False)
    headings_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    images_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    keywords_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    internal_links_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    inferred_audience: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    inferred_industry: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    extraction_status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    extraction_error: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_manual_entry: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    project: Mapped["Project"] = relationship("Project", back_populates="blog_sources")
    generation_jobs: Mapped[list["GenerationJob"]] = relationship(
        "GenerationJob",
        back_populates="blog_source",
        cascade="all, delete-orphan",
    )


class GenerationJob(Base):
    __tablename__ = "generation_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    blog_source_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("blog_sources.id", ondelete="CASCADE"), nullable=False, index=True
    )
    blog_title: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    blog_url: Mapped[str] = mapped_column(String(1000), default="", nullable=False)
    website_url: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    primary_keyword: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    secondary_keywords_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    target_audience: Mapped[str] = mapped_column(Text, default="", nullable=False)
    selected_formats_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)

    approved_article_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    quality_report_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    ppt_structure_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)

    article_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    ppt_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    image_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    pdf_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    video_status: Mapped[str] = mapped_column(String(32), default="skipped", nullable=False)
    overall_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)

    output_base_folder: Mapped[str] = mapped_column(String(1000), default="", nullable=False)
    output_date_folder: Mapped[str] = mapped_column(String(1000), default="", nullable=False)
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    project: Mapped["Project"] = relationship("Project", back_populates="generation_jobs")
    blog_source: Mapped["BlogSource"] = relationship("BlogSource", back_populates="generation_jobs")
    documents: Mapped[list["GeneratedDocument"]] = relationship(
        "GeneratedDocument",
        back_populates="job",
        cascade="all, delete-orphan",
    )
    images: Mapped[list["GeneratedImage"]] = relationship(
        "GeneratedImage",
        back_populates="job",
        cascade="all, delete-orphan",
        order_by="GeneratedImage.image_index",
    )


class GeneratedDocument(Base):
    __tablename__ = "generated_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    job_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("generation_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    doc_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # article | ppt | pdf | source | metadata
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )

    job: Mapped["GenerationJob"] = relationship("GenerationJob", back_populates="documents")


class GeneratedImage(Base):
    __tablename__ = "generated_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    job_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("generation_jobs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    image_index: Mapped[int] = mapped_column(Integer, nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(1000), nullable=False)
    prompt_used: Mapped[str] = mapped_column(Text, default="", nullable=False)
    alt_text: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    job: Mapped["GenerationJob"] = relationship("GenerationJob", back_populates="images")


class AIProviderSetting(Base):
    __tablename__ = "ai_provider_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    provider_name: Mapped[str] = mapped_column(String(64), default="openai", nullable=False)
    base_url: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    text_model: Mapped[str] = mapped_column(String(120), default="gpt-4o-mini", nullable=False)
    image_model: Mapped[str] = mapped_column(String(120), default="dall-e-3", nullable=False)
    # Security: store ONLY the env var key reference, never the actual secret key in SQLite
    api_key_env_var: Mapped[str] = mapped_column(String(120), default="OPENAI_API_KEY", nullable=False)

    default_storage_path: Mapped[str] = mapped_column(String(1000), default=r"D:\Backlink_Content", nullable=False)
    default_word_count_min: Mapped[int] = mapped_column(Integer, default=350, nullable=False)
    default_word_count_max: Mapped[int] = mapped_column(Integer, default=400, nullable=False)
    default_faq_count: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    default_image_count: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    default_ppt_slides: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    default_output_formats_json: Mapped[str] = mapped_column(
        Text, default='["article", "ppt", "image", "pdf"]', nullable=False
    )
    default_language: Mapped[str] = mapped_column(String(64), default="English", nullable=False)
    firebase_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    firebase_sync_storage: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    firebase_project_id: Mapped[str] = mapped_column(String(180), default="", nullable=False)
    firebase_storage_bucket: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    firebase_credentials_env_var: Mapped[str] = mapped_column(
        String(120), default="FIREBASE_CREDENTIALS_PATH", nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now(), nullable=False
    )


class ProjectPptTemplate(Base):
    __tablename__ = "project_ppt_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    template_id: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    template_name: Mapped[str] = mapped_column(String(180), nullable=False)
    design_configuration: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    layout_configuration: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class PptGenerationHistory(Base):
    __tablename__ = "ppt_generation_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    template_id: Mapped[str] = mapped_column(
        String(80), ForeignKey("project_ppt_templates.template_id", ondelete="CASCADE"), nullable=False, index=True
    )
    job_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("generation_jobs.id", ondelete="SET NULL"), nullable=True, index=True
    )
    generated_file: Mapped[str] = mapped_column(String(1000), default="", nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False, index=True)
