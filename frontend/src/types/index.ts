export interface ProjectBranding {
  logo_path: string
  logo_url: string
  primary_color: string
  secondary_color: string
  accent_color: string
}

export interface Project {
  id: number
  name: string
  folder_slug: string
  website_url: string
  description: string
  default_keywords: string
  target_audience: string
  cta_text: string
  ai_writing_instructions: string
  branding: ProjectBranding
  created_at: string
  updated_at: string
}

export interface PromptVersion {
  id: number
  version_number: number
  content: string
  change_note: string
  created_at: string
}

export interface PromptTemplate {
  id: number
  name: string
  prompt_type: 'article' | 'ppt' | 'image'
  content: string
  default_content: string
  is_default: boolean
  is_active: boolean
  project_id: number | null
  project_name: string | null
  version: number
  created_at: string
  updated_at: string
  versions: PromptVersion[]
}

export interface BlogSource {
  id: number
  project_id: number
  blog_url: string
  canonical_url: string
  extracted_title: string
  extracted_topic: string
  extracted_content: string
  headings: string[]
  images: { url: string; alt: string }[]
  keywords: string[]
  inferred_audience: string
  inferred_industry: string
  extraction_status: string
  extraction_error: string
  is_manual_entry: boolean
  created_at: string
}

export interface ArticleSubsection {
  heading: string
  body: string
}

export interface ArticleSection {
  heading: string
  body: string
  subsections: ArticleSubsection[]
}

export interface ArticleFAQ {
  question: string
  answer: string
}

export interface StructuredArticle {
  seo_title: string
  meta_description: string
  h1: string
  introduction: string
  sections: ArticleSection[]
  middle_cta: string
  faqs: ArticleFAQ[]
  conclusion: string
  tags: string[]
}

export interface QualityCheckResult {
  overall_score: number
  body_word_count: number
  word_count_target: string
  word_count_in_range: boolean
  seo_title_length: number
  meta_description_length: number
  faq_count: number
  readability_score: number
  readability_label: string
  keyword_checks: Record<string, boolean>
  keyword_density_percent: number
  repetition_warnings: string[]
  ai_cliche_warnings: string[]
  source_similarity_percent: number
  factual_consistency_warnings: string[]
  plagiarism_disclaimer: string
  passed: boolean
}

export interface GeneratedDocument {
  id: number
  doc_type: string
  file_name: string
  file_path: string
  status: string
  error_message: string
  file_size_bytes: number
  created_at: string
}

export interface GeneratedImage {
  id: number
  image_index: number
  file_name: string
  file_path: string
  preview_url: string
  prompt_used: string
  alt_text: string
  status: string
  error_message: string
}

export interface GenerationJob {
  id: number
  project_id: number
  project_name: string
  blog_source_id: number
  blog_title: string
  blog_url: string
  website_url: string
  primary_keyword: string
  secondary_keywords: string[]
  target_audience: string
  selected_formats: string[]
  approved_article: StructuredArticle | null
  quality_report: QualityCheckResult | null
  ppt_structure: Record<string, unknown> | null
  article_status: string
  ppt_status: string
  image_status: string
  pdf_status: string
  video_status: string
  overall_status: string
  output_base_folder: string
  output_date_folder: string
  error_message: string
  documents: GeneratedDocument[]
  images: GeneratedImage[]
  created_at: string
  updated_at: string
}

export interface DashboardStats {
  total_projects: number
  total_articles: number
  total_ppts: number
  total_images: number
  total_pdfs: number
  total_generated_today: number
  recent_activity: GenerationJob[]
}

export interface AppSettings {
  provider_name: string
  base_url: string
  text_model: string
  image_model: string
  api_key_configured: boolean
  api_key_masked: string
  default_storage_path: string
  default_word_count_min: number
  default_word_count_max: number
  default_faq_count: number
  default_image_count: number
  default_ppt_slides: number
  default_output_formats: string[]
  default_language: string
}

export interface StorageCheckResult {
  path: string
  exists: boolean
  parent_exists: boolean
  writable: boolean
  message: string
}

export interface FirebaseStatus {
  firebase_enabled: boolean
  firebase_sync_storage: boolean
  firebase_project_id: string
  firebase_storage_bucket: string
  credentials_configured: boolean
  client_email: string
}

export interface ProjectPptTemplateItem {
  template_id: string
  project_id: number
  template_name: string
  design_configuration: {
    font_title?: string
    font_body?: string
    motif?: string
    shape?: string
    bg_hero?: string
    bg_content?: string
    card_bg?: string
    card_border?: string
    primary?: string
    secondary?: string
    accent?: string
    text_hero?: string
  }
  layout_configuration: {
    layout_style?: string
    slide_1?: string
    slide_2?: string
    slide_3?: string
    slide_4?: string
    slide_5?: string
  }
  status: string
  created_at: string
}

export interface ProjectPptDesignsGroup {
  project_id: number
  project_name: string
  total_assigned_templates: number
  total_ppts_generated: number
  last_used_template_id: string | null
  last_used_template_name: string | null
  templates: ProjectPptTemplateItem[]
}
