from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


# ---------- Project Schemas ----------
class ProjectBrandingOut(BaseModel):
    logo_path: str = ""
    logo_url: str = ""
    primary_color: str = "#2563EB"
    secondary_color: str = "#0F172A"
    accent_color: str = "#10B981"


class ProjectBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    website_url: str = Field(..., min_length=4, max_length=500)
    description: str = ""
    default_keywords: str = ""
    target_audience: str = ""
    cta_text: str = ""
    ai_writing_instructions: str = ""
    primary_color: str = "#2563EB"
    secondary_color: str = "#0F172A"
    accent_color: str = "#10B981"


class ProjectCreate(ProjectBase):
    pass


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    website_url: Optional[str] = Field(None, min_length=4, max_length=500)
    description: Optional[str] = None
    default_keywords: Optional[str] = None
    target_audience: Optional[str] = None
    cta_text: Optional[str] = None
    ai_writing_instructions: Optional[str] = None
    primary_color: Optional[str] = None
    secondary_color: Optional[str] = None
    accent_color: Optional[str] = None


class ProjectOut(BaseModel):
    id: int
    name: str
    folder_slug: str
    website_url: str
    description: str
    default_keywords: str
    target_audience: str
    cta_text: str
    ai_writing_instructions: str
    branding: ProjectBrandingOut
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------- Prompt Schemas ----------
class PromptVersionOut(BaseModel):
    id: int
    version_number: int
    content: str
    change_note: str
    created_at: datetime

    model_config = {"from_attributes": True}


class PromptTemplateCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    prompt_type: str = Field(..., pattern="^(article|ppt|image)$")
    content: str = Field(..., min_length=10)
    project_id: Optional[int] = None
    is_active: bool = True


class PromptTemplateUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=160)
    content: Optional[str] = Field(None, min_length=10)
    project_id: Optional[int] = None
    is_active: Optional[bool] = None
    change_note: str = "Updated via Prompt Manager"


class PromptPreviewRequest(BaseModel):
    content: str
    project_id: Optional[int] = None
    blog_url: str = "https://example.com/sample-blog"
    blog_title: str = "Sample Blog Topic"
    blog_content: str = "Sample extracted article summary for preview."
    primary_keyword: str = "sample keyword"
    secondary_keywords: str = "related topic, practical guide"
    target_audience: str = "General readers"
    cta_text: str = ""


class PromptTemplateOut(BaseModel):
    id: int
    name: str
    prompt_type: str
    content: str
    default_content: str
    is_default: bool
    is_active: bool
    project_id: Optional[int]
    project_name: Optional[str] = None
    version: int
    created_at: datetime
    updated_at: datetime
    versions: list[PromptVersionOut] = []

    model_config = {"from_attributes": True}


# ---------- Extraction Schemas ----------
class ExtractBlogRequest(BaseModel):
    project_id: int
    blog_url: str


class ManualBlogRequest(BaseModel):
    project_id: int
    blog_url: str = ""
    blog_title: str = Field(..., min_length=1)
    blog_topic: str = ""
    blog_content: str = Field(..., min_length=20)
    primary_keyword: str = ""
    secondary_keywords: list[str] = []
    target_audience: str = ""


class BlogSourceOut(BaseModel):
    id: int
    project_id: int
    blog_url: str
    canonical_url: str
    extracted_title: str
    extracted_topic: str
    extracted_content: str
    headings: list[str] = []
    images: list[dict[str, str]] = []
    keywords: list[str] = []
    inferred_audience: str
    inferred_industry: str
    extraction_status: str
    extraction_error: str
    is_manual_entry: bool
    created_at: datetime


# ---------- Structured Article & Quality Schemas ----------
class ArticleSubsection(BaseModel):
    heading: str
    body: str


class ArticleSection(BaseModel):
    heading: str
    body: str
    subsections: list[ArticleSubsection] = []


class ArticleFAQ(BaseModel):
    question: str
    answer: str


class StructuredArticle(BaseModel):
    seo_title: str
    meta_description: str
    h1: str
    introduction: str
    sections: list[ArticleSection]
    middle_cta: str
    faqs: list[ArticleFAQ]
    conclusion: str
    tags: list[str]


class QualityCheckResult(BaseModel):
    overall_score: int
    body_word_count: int
    word_count_target: str
    word_count_in_range: bool
    seo_title_length: int
    meta_description_length: int
    faq_count: int
    readability_score: float
    readability_label: str
    keyword_checks: dict[str, bool]
    keyword_density_percent: float
    repetition_warnings: list[str]
    ai_cliche_warnings: list[str]
    source_similarity_percent: float
    factual_consistency_warnings: list[str]
    plagiarism_disclaimer: str
    passed: bool


# ---------- Generation Job Schemas ----------
class StartArticleDraftRequest(BaseModel):
    project_id: int
    blog_source_id: int
    blog_title: Optional[str] = None
    blog_topic: Optional[str] = None
    blog_content: Optional[str] = None
    primary_keyword: str = ""
    secondary_keywords: list[str] = []
    target_audience: str = ""
    website_url: Optional[str] = None
    selected_formats: list[str] = ["article", "ppt", "image", "pdf"]
    article_prompt_id: Optional[int] = None
    use_ai: bool = True


class ApproveAndExportRequest(BaseModel):
    article: StructuredArticle
    selected_formats: Optional[list[str]] = None
    ppt_prompt_id: Optional[int] = None
    image_prompt_id: Optional[int] = None
    use_ai: bool = True
    video_source: str = "ppt"  # "ppt" | "youtube"
    youtube_url: str = ""


class RetryFormatRequest(BaseModel):
    formats: list[str]
    use_ai: bool = True
    video_source: str = "ppt"
    youtube_url: str = ""


class GeneratedDocumentOut(BaseModel):
    id: int
    doc_type: str
    file_name: str
    file_path: str
    status: str
    error_message: str
    file_size_bytes: int
    created_at: datetime

    model_config = {"from_attributes": True}


class GeneratedImageOut(BaseModel):
    id: int
    image_index: int
    file_name: str
    file_path: str
    preview_url: str = ""
    prompt_used: str
    alt_text: str
    status: str
    error_message: str

    model_config = {"from_attributes": True}


class GenerationJobOut(BaseModel):
    id: int
    project_id: int
    project_name: str
    blog_source_id: int
    blog_title: str
    blog_url: str
    website_url: str
    primary_keyword: str
    secondary_keywords: list[str]
    target_audience: str
    selected_formats: list[str]
    approved_article: Optional[dict[str, Any]] = None
    quality_report: Optional[dict[str, Any]] = None
    ppt_structure: Optional[dict[str, Any]] = None
    article_status: str
    ppt_status: str
    image_status: str
    pdf_status: str
    video_status: str = "skipped"
    overall_status: str
    output_base_folder: str
    output_date_folder: str
    error_message: str
    documents: list[GeneratedDocumentOut] = []
    images: list[GeneratedImageOut] = []
    created_at: datetime
    updated_at: datetime


# ---------- Dashboard & Settings Schemas ----------
class DashboardStatsOut(BaseModel):
    total_projects: int
    total_articles: int
    total_ppts: int
    total_images: int
    total_pdfs: int
    total_generated_today: int
    recent_activity: list[GenerationJobOut]


class SettingsOut(BaseModel):
    provider_name: str
    base_url: str
    text_model: str
    image_model: str
    api_key_configured: bool
    api_key_masked: str
    default_storage_path: str
    default_word_count_min: int
    default_word_count_max: int
    default_faq_count: int
    default_image_count: int
    default_ppt_slides: int
    default_output_formats: list[str]
    default_language: str


class SettingsUpdate(BaseModel):
    provider_name: Optional[str] = None
    base_url: Optional[str] = None
    text_model: Optional[str] = None
    image_model: Optional[str] = None
    api_key: Optional[str] = None  # Written ONLY to .env, never to SQLite
    default_storage_path: Optional[str] = None
    default_word_count_min: Optional[int] = Field(None, ge=100, le=2000)
    default_word_count_max: Optional[int] = Field(None, ge=150, le=3000)
    default_faq_count: Optional[int] = Field(None, ge=1, le=10)
    default_image_count: Optional[int] = Field(None, ge=1, le=5)
    default_ppt_slides: Optional[int] = Field(None, ge=5, le=5)
    default_output_formats: Optional[list[str]] = None
    default_language: Optional[str] = None


class StorageCheckRequest(BaseModel):
    path: str


class StorageCheckOut(BaseModel):
    path: str
    exists: bool
    parent_exists: bool
    writable: bool
    message: str


class OpenPathRequest(BaseModel):
    path: str
