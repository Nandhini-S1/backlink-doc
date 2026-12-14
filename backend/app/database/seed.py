from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from backend.app.core.config import LOGOS_DIR, PROMPTS_DIR, get_settings
from backend.app.core.security import sanitize_folder_segment
from backend.app.database.session import Base, engine
from backend.app.models.entities import (
    AIProviderSetting,
    Project,
    ProjectBranding,
    PromptTemplate,
    PromptVersion,
)


INITIAL_PROJECTS = [
    {
        "name": "Achaani",
        "website_url": "https://achaani.org/",
        "description": "Achaani digital platform and community initiatives.",
        "default_keywords": "community empowerment, social impact, local initiatives",
        "target_audience": "Community members, supporters, and general readers",
        "cta_text": "Explore more initiatives and updates on Achaani today.",
        "ai_writing_instructions": "Use a warm, clear, people-focused editorial tone.",
        "primary_color": "#1D4ED8",
        "secondary_color": "#0F172A",
        "accent_color": "#10B981",
    },
    {
        "name": "Aindhin",
        "website_url": "https://aindhin.com/",
        "description": "Aindhin digital brand, services, and informational hub.",
        "default_keywords": "Aindhin, modern solutions, practical guidance",
        "target_audience": "Professionals, customers, and online readers",
        "cta_text": "Visit Aindhin to learn more and explore available solutions.",
        "ai_writing_instructions": "Maintain a crisp, informative, trustworthy business tone.",
        "primary_color": "#0F766E",
        "secondary_color": "#134E4A",
        "accent_color": "#F59E0B",
    },
    {
        "name": "Little Natura",
        "website_url": "https://littlenatura.com/",
        "description": "Little Natura natural living, eco-friendly lifestyle, and everyday products.",
        "default_keywords": "natural products, eco-friendly living, sustainable choices",
        "target_audience": "Eco-conscious families and everyday natural-living shoppers",
        "cta_text": "Discover thoughtful natural products at Little Natura.",
        "ai_writing_instructions": "Write in a fresh, grounded, authentic lifestyle tone without exaggerated claims.",
        "primary_color": "#15803D",
        "secondary_color": "#14532D",
        "accent_color": "#84CC16",
    },
    {
        "name": "Kathaikalam",
        "website_url": "https://www.kathaikalam.com/",
        "description": "Kathaikalam storytelling, literature, culture, and creative writing platform.",
        "default_keywords": "storytelling, creative writing, cultural narratives, reading",
        "target_audience": "Readers, writers, and literature enthusiasts",
        "cta_text": "Read more original stories and features on Kathaikalam.",
        "ai_writing_instructions": "Use an engaging, expressive literary and editorial tone.",
        "primary_color": "#7C3AED",
        "secondary_color": "#2E1065",
        "accent_color": "#EC4899",
    },
    {
        "name": "Darpan Foundation",
        "website_url": "https://darpanfoundation.com/",
        "description": "Darpan Foundation social welfare, education, and nonprofit outreach.",
        "default_keywords": "nonprofit outreach, community welfare, social development",
        "target_audience": "Donors, volunteers, educators, and community partners",
        "cta_text": "Learn how Darpan Foundation supports meaningful community programs.",
        "ai_writing_instructions": "Use an empathetic, transparent, and mission-driven tone.",
        "primary_color": "#B45309",
        "secondary_color": "#451A03",
        "accent_color": "#0EA5E9",
    },
    {
        "name": "Genesis IVF",
        "website_url": "https://genesisivf.org/",
        "description": "Genesis IVF fertility guidance, reproductive care awareness, and patient resources.",
        "default_keywords": "fertility awareness, reproductive care, patient guidance",
        "target_audience": "Individuals and families seeking clear, supportive fertility information",
        "cta_text": "Visit Genesis IVF for trusted educational resources and guidance.",
        "ai_writing_instructions": "Maintain a compassionate, medically responsible tone with no invented clinical claims or guarantees.",
        "primary_color": "#0284C7",
        "secondary_color": "#0C4A6E",
        "accent_color": "#14B8A6",
    },
    {
        "name": "Fortune City",
        "website_url": "https://fortunecity.in/",
        "description": "Fortune City real estate, residential developments, and property insights.",
        "default_keywords": "real estate, residential property, urban living, homebuying",
        "target_audience": "Homebuyers, investors, and property researchers",
        "cta_text": "Explore residential opportunities and project details at Fortune City.",
        "ai_writing_instructions": "Use a clear, practical, transparent real-estate advisory tone.",
        "primary_color": "#DC2626",
        "secondary_color": "#1E293B",
        "accent_color": "#F59E0B",
    },
    {
        "name": "Obc jobs",
        "website_url": "https://jobs.obcrights.org/",
        "description": "OBC Jobs career opportunities, notifications, and employment updates.",
        "default_keywords": "job updates, career opportunities, recruitment alerts",
        "target_audience": "Job seekers, graduates, and career applicants",
        "cta_text": "Visit Obc jobs to explore the latest career opportunities and updates.",
        "ai_writing_instructions": "Use a clear, helpful, accurate career-guidance tone.",
        "primary_color": "#2563EB",
        "secondary_color": "#1E293B",
        "accent_color": "#10B981",
    },
    {
        "name": "Obc rights",
        "website_url": "https://obcrights.org/",
        "description": "OBC Rights community awareness, social welfare, and public information.",
        "default_keywords": "community rights, public awareness, social welfare",
        "target_audience": "Citizens, students, and community members",
        "cta_text": "Visit Obc rights for verified resources and community updates.",
        "ai_writing_instructions": "Maintain a factual, respectful, informative public-interest tone.",
        "primary_color": "#4F46E5",
        "secondary_color": "#1E1B4B",
        "accent_color": "#06B6D4",
    },
    {
        "name": "Whatscore",
        "website_url": "https://whatsscore.com/",
        "description": "Whatscore live scores, sports updates, and match insights.",
        "default_keywords": "live scores, sports updates, match insights",
        "target_audience": "Sports fans and online readers",
        "cta_text": "Check Whatscore for fast match updates and sports coverage.",
        "ai_writing_instructions": "Use an engaging, concise, energetic sports-editorial tone.",
        "primary_color": "#059669",
        "secondary_color": "#064E3B",
        "accent_color": "#F59E0B",
    },
    {
        "name": "Quivera",
        "website_url": "https://qiveradigital.com/",
        "description": "Quivera digital marketing, technology, and brand growth solutions.",
        "default_keywords": "digital marketing, brand growth, web solutions",
        "target_audience": "Businesses, founders, and marketing teams",
        "cta_text": "Connect with Quivera to explore digital growth solutions.",
        "ai_writing_instructions": "Use a modern, practical, results-oriented digital business tone.",
        "primary_color": "#7C3AED",
        "secondary_color": "#0F172A",
        "accent_color": "#EC4899",
    },
    {
        "name": "Vibehaus",
        "website_url": "https://vibehausbrew.com/",
        "description": "Vibehaus craft beverages, cafe culture, and brewing experiences.",
        "default_keywords": "craft brew, cafe culture, specialty beverages",
        "target_audience": "Coffee and craft beverage enthusiasts",
        "cta_text": "Visit Vibehaus to explore our brews and cafe updates.",
        "ai_writing_instructions": "Use a warm, inviting, modern lifestyle tone.",
        "primary_color": "#92400E",
        "secondary_color": "#451A03",
        "accent_color": "#F59E0B",
    },
    {
        "name": "tiny joys",
        "website_url": "https://tinyjoys.in/",
        "description": "tiny joys thoughtful gifts, everyday delights, and curated lifestyle finds.",
        "default_keywords": "thoughtful gifts, curated lifestyle, everyday joys",
        "target_audience": "Shoppers, families, and gift seekers",
        "cta_text": "Explore tiny joys for curated gifts and everyday inspiration.",
        "ai_writing_instructions": "Use a cheerful, warm, approachable editorial tone.",
        "primary_color": "#EC4899",
        "secondary_color": "#500724",
        "accent_color": "#F59E0B",
    },
    {
        "name": "Aadayar cafe",
        "website_url": "https://adyarcafe.com/",
        "description": "Aadayar cafe dining, snacks, beverages, and hospitality.",
        "default_keywords": "cafe dining, fresh snacks, hospitality",
        "target_audience": "Food lovers, families, and local diners",
        "cta_text": "Visit Aadayar cafe for fresh food and welcoming hospitality.",
        "ai_writing_instructions": "Use an appetizing, friendly, welcoming tone.",
        "primary_color": "#B45309",
        "secondary_color": "#292524",
        "accent_color": "#10B981",
    },
    {
        "name": "Ezytalk",
        "website_url": "https://ezytalk.in/",
        "description": "Ezytalk communication, language learning, and speaking confidence.",
        "default_keywords": "communication skills, spoken fluency, language learning",
        "target_audience": "Students, professionals, and language learners",
        "cta_text": "Start building confident communication with Ezytalk.",
        "ai_writing_instructions": "Use a clear, encouraging, practical educational tone.",
        "primary_color": "#2563EB",
        "secondary_color": "#0F172A",
        "accent_color": "#06B6D4",
    },
    {
        "name": "Edf",
        "website_url": "https://erodediabetesfoundation.org/",
        "description": "Erode Diabetes Foundation diabetes awareness, care, and community health education.",
        "default_keywords": "diabetes awareness, community health, preventive care",
        "target_audience": "Patients, families, and health-conscious readers",
        "cta_text": "Visit Edf for trusted diabetes awareness and community resources.",
        "ai_writing_instructions": "Maintain a supportive, responsible health-education tone with no fabricated claims.",
        "primary_color": "#0284C7",
        "secondary_color": "#0C4A6E",
        "accent_color": "#10B981",
    },
    {
        "name": "CK",
        "website_url": "https://www.ckmh.in/",
        "description": "CK healthcare services, patient care, and medical support.",
        "default_keywords": "healthcare services, patient care, medical support",
        "target_audience": "Patients, families, and local community members",
        "cta_text": "Visit CK for patient resources and healthcare information.",
        "ai_writing_instructions": "Maintain a clear, compassionate, trustworthy tone.",
        "primary_color": "#0F766E",
        "secondary_color": "#134E4A",
        "accent_color": "#3B82F6",
    },
    {
        "name": "S2A",
        "website_url": "https://s2academy.in/",
        "description": "S2A Academy training, coaching, and skill development programs.",
        "default_keywords": "skill development, academy training, student coaching",
        "target_audience": "Students, aspirants, and lifelong learners",
        "cta_text": "Explore courses and training programs at S2A Academy.",
        "ai_writing_instructions": "Use a motivating, structured, student-friendly tone.",
        "primary_color": "#4F46E5",
        "secondary_color": "#1E1B4B",
        "accent_color": "#F59E0B",
    },
    {
        "name": "Vanam",
        "website_url": "https://vanamindiafoundation.org/",
        "description": "Vanam India Foundation environmental conservation, tree planting, and sustainability.",
        "default_keywords": "environmental conservation, green initiatives, sustainability",
        "target_audience": "Eco-conscious citizens, volunteers, and partners",
        "cta_text": "Support green initiatives and learn more at Vanam.",
        "ai_writing_instructions": "Use an inspiring, grounded, nature-focused editorial tone.",
        "primary_color": "#15803D",
        "secondary_color": "#14532D",
        "accent_color": "#84CC16",
    },
    {
        "name": "Sakthi",
        "website_url": "https://sakthidevicharitabletrust.com/",
        "description": "Sakthi Devi Charitable Trust social welfare, charity, and community service.",
        "default_keywords": "charitable trust, community service, social welfare",
        "target_audience": "Donors, volunteers, and community supporters",
        "cta_text": "Learn how Sakthi supports meaningful community initiatives.",
        "ai_writing_instructions": "Use an empathetic, transparent, service-oriented tone.",
        "primary_color": "#DC2626",
        "secondary_color": "#450A0A",
        "accent_color": "#F59E0B",
    },
    {
        "name": "Nallorvattam",
        "website_url": "https://www.nallorevattam.org/",
        "description": "Nallorvattam community initiatives, culture, and social outreach.",
        "default_keywords": "community outreach, social initiatives, cultural engagement",
        "target_audience": "Community members, readers, and volunteers",
        "cta_text": "Connect with Nallorvattam to explore ongoing community programs.",
        "ai_writing_instructions": "Use a warm, inclusive, community-first tone.",
        "primary_color": "#0EA5E9",
        "secondary_color": "#0F172A",
        "accent_color": "#10B981",
    },
    {
        "name": "Edf tech",
        "website_url": "https://edftech.in/",
        "description": "Edf tech digital technology, software solutions, and innovation.",
        "default_keywords": "technology solutions, software development, digital innovation",
        "target_audience": "Businesses, tech teams, and digital adopters",
        "cta_text": "Visit Edf tech to explore modern technology solutions.",
        "ai_writing_instructions": "Use a clear, modern, technical yet accessible tone.",
        "primary_color": "#2563EB",
        "secondary_color": "#0F172A",
        "accent_color": "#06B6D4",
    },
    {
        "name": "Run",
        "website_url": "https://run.kanavu.org/",
        "description": "Kanavu Run community fitness, marathon, and social impact events.",
        "default_keywords": "community run, fitness event, marathon",
        "target_audience": "Runners, fitness enthusiasts, and community participants",
        "cta_text": "Join and learn more at Kanavu Run.",
        "ai_writing_instructions": "Use an energetic, motivating, community-centered tone.",
        "primary_color": "#EA580C",
        "secondary_color": "#431407",
        "accent_color": "#F59E0B",
    },
    {
        "name": "Help",
        "website_url": "https://kanavu.help/",
        "description": "Kanavu Help community support, social assistance, and outreach.",
        "default_keywords": "community support, social assistance, outreach",
        "target_audience": "Volunteers, donors, and community members",
        "cta_text": "Visit Kanavu Help to support or explore assistance programs.",
        "ai_writing_instructions": "Use a compassionate, clear, trustworthy tone.",
        "primary_color": "#0D9488",
        "secondary_color": "#134E4A",
        "accent_color": "#10B981",
    },
    {
        "name": "School",
        "website_url": "https://kanavu.school/",
        "description": "Kanavu School education, student learning, and academic programs.",
        "default_keywords": "school education, student learning, academic growth",
        "target_audience": "Students, parents, and educators",
        "cta_text": "Explore learning programs and updates at Kanavu School.",
        "ai_writing_instructions": "Use an encouraging, parent- and student-friendly educational tone.",
        "primary_color": "#4F46E5",
        "secondary_color": "#1E1B4B",
        "accent_color": "#F59E0B",
    },
    {
        "name": "Triphire",
        "website_url": "https://triphire.in/",
        "description": "Triphire talent hiring, career opportunities, and recruitment solutions.",
        "default_keywords": "hiring solutions, talent recruitment, career growth",
        "target_audience": "Employers, recruiters, and job seekers",
        "cta_text": "Connect with Triphire for hiring and career opportunities.",
        "ai_writing_instructions": "Use a crisp, professional, practical HR & recruitment tone.",
        "primary_color": "#7C3AED",
        "secondary_color": "#2E1065",
        "accent_color": "#EC4899",
    },
    {
        "name": "Growmax",
        "website_url": "https://growmaxfintech.com/",
        "description": "Growmax Fintech financial services, wealth planning, and fintech solutions.",
        "default_keywords": "fintech solutions, financial planning, digital finance",
        "target_audience": "Investors, professionals, and growing businesses",
        "cta_text": "Explore smart financial solutions with Growmax.",
        "ai_writing_instructions": "Use a transparent, responsible, clear financial-education tone.",
        "primary_color": "#059669",
        "secondary_color": "#064E3B",
        "accent_color": "#0EA5E9",
    },
    {
        "name": "thalirkids dental",
        "website_url": "https://thalirkidsdental.com/",
        "description": "Thalir Kids Dental pediatric dental care and children's oral health.",
        "default_keywords": "pediatric dental care, kids oral health, gentle dentistry",
        "target_audience": "Parents and families seeking children's dental guidance",
        "cta_text": "Visit thalirkids dental for gentle pediatric dental care resources.",
        "ai_writing_instructions": "Use a warm, reassuring, parent-friendly health-education tone.",
        "primary_color": "#0284C7",
        "secondary_color": "#0C4A6E",
        "accent_color": "#14B8A6",
    },
    {
        "name": "sriPonnimedical center",
        "website_url": "https://sriponnimedicalcentre.com/",
        "description": "Sri Ponni Medical Centre healthcare services and patient care.",
        "default_keywords": "medical centre, healthcare services, patient care",
        "target_audience": "Patients, families, and local residents",
        "cta_text": "Visit sriPonnimedical center for healthcare services and patient guidance.",
        "ai_writing_instructions": "Use a clear, compassionate, medically responsible tone.",
        "primary_color": "#DC2626",
        "secondary_color": "#450A0A",
        "accent_color": "#3B82F6",
    },
    {
        "name": "tech",
        "website_url": "https://tech.kanavu.org/",
        "description": "Kanavu Tech digital literacy, coding, and community tech initiatives.",
        "default_keywords": "digital literacy, tech education, community innovation",
        "target_audience": "Students, developers, and tech learners",
        "cta_text": "Explore tech programs and resources at Kanavu Tech.",
        "ai_writing_instructions": "Use a practical, clear, innovation-focused tone.",
        "primary_color": "#1D4ED8",
        "secondary_color": "#0F172A",
        "accent_color": "#10B981",
    },
    {
        "name": "ksr",
        "website_url": "https://ksrce.ac.in/",
        "description": "KSR College of Engineering higher education, engineering, and research.",
        "default_keywords": "engineering education, college programs, academic excellence",
        "target_audience": "Students, parents, and academic researchers",
        "cta_text": "Learn more about academic programs and campus life at ksr.",
        "ai_writing_instructions": "Use an informative, academic, student-focused tone.",
        "primary_color": "#B45309",
        "secondary_color": "#451A03",
        "accent_color": "#2563EB",
    },
]


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    clean = hex_color.lstrip("#")
    if len(clean) != 6:
        return (37, 99, 235)
    return tuple(int(clean[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def generate_default_logo(project_name: str, primary_color: str, accent_color: str) -> Path:
    """Create a crisp monogram PNG logo in uploads/logos/ if one does not exist."""
    LOGOS_DIR.mkdir(parents=True, exist_ok=True)
    slug = sanitize_folder_segment(project_name).lower()
    logo_file = LOGOS_DIR / f"{slug}_default.png"
    if logo_file.exists():
        return logo_file

    width, height = 420, 120
    img = Image.new("RGBA", (width, height), (255, 255, 255, 0))
    draw = ImageDraw.Draw(img)

    p_rgb = _hex_to_rgb(primary_color)
    a_rgb = _hex_to_rgb(accent_color)

    # Rounded badge on left
    draw.rounded_rectangle([4, 12, 96, 104], radius=20, fill=p_rgb + (255,))
    draw.ellipse([68, 18, 88, 38], fill=a_rgb + (255,))

    initials = "".join(part[0].upper() for part in project_name.split()[:2]) or project_name[:2].upper()
    try:
        font_badge = ImageFont.truetype("arialbd.ttf", 36)
        font_title = ImageFont.truetype("arialbd.ttf", 28)
    except OSError:
        font_badge = ImageFont.load_default()
        font_title = ImageFont.load_default()

    bbox = draw.textbbox((0, 0), initials, font=font_badge)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    draw.text((50 - tw / 2, 58 - th / 2 - 4), initials, fill=(255, 255, 255, 255), font=font_badge)

    # Project name text next to badge
    draw.text((114, 42), project_name[:22], fill=(15, 23, 42, 255), font=font_title)
    img.save(logo_file, format="PNG")
    return logo_file


def _load_prompt_file(filename: str, fallback: str) -> str:
    path = PROMPTS_DIR / filename
    if path.exists():
        return path.read_text(encoding="utf-8")
    return fallback


def _ensure_sqlite_columns(db: Session) -> None:
    """Non-destructively add new columns to existing SQLite tables if missing."""
    bind = db.get_bind()
    inspector = inspect(bind)
    if "ai_provider_settings" in inspector.get_table_names():
        existing_cols = {c["name"] for c in inspector.get_columns("ai_provider_settings")}
        alter_stmts = {
            "firebase_enabled": "ALTER TABLE ai_provider_settings ADD COLUMN firebase_enabled BOOLEAN NOT NULL DEFAULT 0",
            "firebase_sync_storage": "ALTER TABLE ai_provider_settings ADD COLUMN firebase_sync_storage BOOLEAN NOT NULL DEFAULT 1",
            "firebase_project_id": "ALTER TABLE ai_provider_settings ADD COLUMN firebase_project_id VARCHAR(180) NOT NULL DEFAULT ''",
            "firebase_storage_bucket": "ALTER TABLE ai_provider_settings ADD COLUMN firebase_storage_bucket VARCHAR(255) NOT NULL DEFAULT ''",
            "firebase_credentials_env_var": "ALTER TABLE ai_provider_settings ADD COLUMN firebase_credentials_env_var VARCHAR(120) NOT NULL DEFAULT 'FIREBASE_CREDENTIALS_PATH'",
        }
        for col, stmt in alter_stmts.items():
            if col not in existing_cols:
                db.execute(text(stmt))
        db.commit()
    if "blog_sources" in inspector.get_table_names():
        bs_cols = {c["name"] for c in inspector.get_columns("blog_sources")}
        if "internal_links_json" not in bs_cols:
            db.execute(text("ALTER TABLE blog_sources ADD COLUMN internal_links_json TEXT NOT NULL DEFAULT '[]'"))
            db.commit()
    if "generation_jobs" in inspector.get_table_names():
        gj_cols = {c["name"] for c in inspector.get_columns("generation_jobs")}
        if "video_status" not in gj_cols:
            db.execute(text("ALTER TABLE generation_jobs ADD COLUMN video_status VARCHAR(32) NOT NULL DEFAULT 'skipped'"))
            db.commit()
    if "project_brandings" in inspector.get_table_names():
        pb_cols = {c["name"] for c in inspector.get_columns("project_brandings")}
        if "logo_data_b64" not in pb_cols:
            db.execute(text("ALTER TABLE project_brandings ADD COLUMN logo_data_b64 TEXT NOT NULL DEFAULT ''"))
            db.commit()


def init_db_and_seed(db: Session) -> None:
    """Create tables and seed initial projects, default prompts, and settings idempotently."""
    Base.metadata.create_all(bind=db.get_bind())
    _ensure_sqlite_columns(db)
    settings = get_settings()

    # 1. Seed initial projects
    for item in INITIAL_PROJECTS:
        existing = db.query(Project).filter(Project.name == item["name"]).first()
        if not existing:
            logo_path = generate_default_logo(item["name"], item["primary_color"], item["accent_color"])
            project = Project(
                name=item["name"],
                folder_slug=sanitize_folder_segment(item["name"]),
                website_url=item["website_url"],
                description=item["description"],
                default_keywords=item["default_keywords"],
                target_audience=item["target_audience"],
                cta_text=item["cta_text"],
                ai_writing_instructions=item["ai_writing_instructions"],
            )
            db.add(project)
            db.flush()

            branding = ProjectBranding(
                project_id=project.id,
                logo_path=str(logo_path),
                primary_color=item["primary_color"],
                secondary_color=item["secondary_color"],
                accent_color=item["accent_color"],
            )
            db.add(branding)

    # 2. Seed global default prompts
    default_prompts = [
        ("Global Default Article Prompt", "article", "article_prompt.txt"),
        ("Global Default PPT Prompt", "ppt", "ppt_prompt.txt"),
        ("Global Default Image Prompt", "image", "image_prompt.txt"),
    ]
    for name, p_type, filename in default_prompts:
        existing_prompt = (
            db.query(PromptTemplate)
            .filter(
                PromptTemplate.prompt_type == p_type,
                PromptTemplate.is_default.is_(True),
                PromptTemplate.project_id.is_(None),
            )
            .first()
        )
        if not existing_prompt:
            content = _load_prompt_file(filename, f"Default {p_type} prompt for {{{{project_name}}}}")
            tpl = PromptTemplate(
                name=name,
                prompt_type=p_type,
                content=content,
                default_content=content,
                is_default=True,
                is_active=True,
                project_id=None,
                version=1,
            )
            db.add(tpl)
            db.flush()
            db.add(
                PromptVersion(
                    template_id=tpl.id,
                    version_number=1,
                    content=content,
                    change_note="Initial default template",
                )
            )

    # 3. Seed AI & General settings
    existing_settings = db.query(AIProviderSetting).first()
    if not existing_settings:
        db.add(
            AIProviderSetting(
                provider_name=settings.ai_provider,
                base_url=settings.openai_base_url,
                text_model=settings.openai_text_model,
                image_model=settings.openai_image_model,
                api_key_env_var="OPENAI_API_KEY",
                default_storage_path=settings.default_storage_path,
                default_word_count_min=350,
                default_word_count_max=400,
                default_faq_count=5,
                default_image_count=3,
                default_ppt_slides=5,
                default_output_formats_json='["article", "ppt", "image", "pdf"]',
                default_language="English",
                firebase_enabled=settings.firebase_enabled,
                firebase_project_id=settings.firebase_project_id,
                firebase_storage_bucket=settings.firebase_storage_bucket,
            )
        )
    else:
        if not existing_settings.firebase_project_id and settings.firebase_project_id:
            existing_settings.firebase_project_id = settings.firebase_project_id
        if not existing_settings.firebase_storage_bucket and settings.firebase_storage_bucket:
            existing_settings.firebase_storage_bucket = settings.firebase_storage_bucket

    # 4. Migrate / ensure 5 exclusive PPT templates for every existing project
    from backend.app.services.powerpoint.templates import ensure_project_ppt_templates

    for existing_proj in db.query(Project).order_by(Project.id.asc()).all():
        ensure_project_ppt_templates(db, existing_proj)

    db.commit()
