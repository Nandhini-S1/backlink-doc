from __future__ import annotations

import json
import zipfile
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import pytest
from docx import Document
from fastapi.testclient import TestClient
from PIL import Image
from pptx import Presentation
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.security import SecurityValidationError, validate_external_url
from backend.app.database.seed import init_db_and_seed
from backend.app.database.session import Base, get_db
from backend.app.main import app
from backend.app.models.entities import AIProviderSetting
from backend.app.schemas.schemas import StructuredArticle
from backend.app.services.ai.provider import AIProvider
from backend.app.services.article.docx_generator import generate_article_docx
from backend.app.services.article.quality import count_article_body_words, evaluate_article_quality
from backend.app.services.extraction.extractor import parse_blog_html
from backend.app.services.pdf.generator import generate_article_pdf
from backend.app.services.powerpoint.generator import build_presentation_pptx
from backend.app.services.storage.folder_manager import (
    check_storage_availability,
    prepare_generation_folders,
)


def _make_sample_png_bytes(color: tuple[int, int, int] = (40, 120, 210)) -> bytes:
    buf = BytesIO()
    img = Image.new("RGB", (320, 200), color=color)
    img.save(buf, format="PNG")
    return buf.getvalue()


SAMPLE_ARTICLE_DICT = {
    "seo_title": "Sustainable Packaging Guide for Modern Homes",
    "meta_description": "Discover practical sustainable packaging habits that reduce household waste and support eco-friendly living every day.",
    "h1": "A Practical Sustainable Packaging Guide for Everyday Living",
    "introduction": (
        "Choosing sustainable packaging is one of the simplest ways households can cut daily waste without "
        "overhauling their entire routine. When families understand which materials actually break down or recycle "
        "cleanly, smarter shopping decisions follow naturally across groceries, personal care, and home supplies."
    ),
    "sections": [
        {
            "heading": "Why Sustainable Packaging Matters at Home",
            "body": (
                "Single-use wrappers and mixed plastics often end up in landfills because local sorting facilities "
                "cannot separate bonded foil, film, and resin layers. Selecting concentrated refills, reusable glass "
                "jars, and unbleached paperboard reduces household clutter while keeping valuable materials circulating "
                "longer in community recovery streams. Over several months, even modest swaps noticeably lighten "
                "weekly curbside bins and lower unnecessary shipping volume."
            ),
            "subsections": [
                {
                    "heading": "Simple Swaps That Stick",
                    "body": (
                        "Start with high-turnover pantry staples, laundry detergents, and personal care refills rather "
                        "than trying to change every cabinet overnight. Buying concentrated refills in recyclable "
                        "containers cuts transport weight, saves shelf space, and builds steady household habits "
                        "that everyone can follow without confusion or extra chores."
                    ),
                }
            ],
        },
        {
            "heading": "How to Evaluate Eco Claims Honestly",
            "body": (
                "Look beyond vague green slogans and inspect disposal symbols, minimal ink coatings, and your city's "
                "composting or recycling rules before placing items in a bin. Transparent brands explain clearly "
                "how each container should be rinsed, reused, or recycled so good intentions lead to real results."
            ),
            "subsections": [],
        },
    ],
    "middle_cta": "Explore thoughtfully crafted, eco-conscious everyday essentials with Little Natura.",
    "faqs": [
        {
            "question": "What makes sustainable packaging different from regular plastic?",
            "answer": "It prioritizes easily recyclable, reusable, or responsibly sourced materials with minimal mixed-layer waste.",
        },
        {
            "question": "Are compostable pouches always accepted in curbside bins?",
            "answer": "Not always. Many compostable films require commercial composting facilities rather than standard curbside recycling.",
        },
        {
            "question": "How can families start reducing packaging waste today?",
            "answer": "Begin by switching one high-frequency item, such as soap or dry grains, to refillable containers.",
        },
        {
            "question": "Does glass always beat lightweight recycled paper?",
            "answer": "Both have merits: glass excels for repeated home reuse, while paperboard works well for dry goods.",
        },
        {
            "question": "Where can readers find reliable sustainable packaging tips?",
            "answer": "Check brand material guides and municipal recycling directories before tossing unfamiliar wraps.",
        },
    ],
    "conclusion": (
        "Adopting sustainable packaging works best through steady, realistic habits. Small choices across groceries "
        "and household care steadily build cleaner routines for everyone."
    ),
    "tags": ["sustainable packaging", "eco-friendly living", "zero waste", "green home", "recycling"],
}

SAMPLE_PPT_DICT = {
    "slide_1": {
        "title": "Sustainable Packaging Guide",
        "subtitle": "Practical everyday swaps for eco-conscious homes",
    },
    "slide_2": {
        "heading": "Key Packaging Insights",
        "sections": [
            {"title": "Avoid Mixed Plastics", "description": "Bonded layers are hard for local recyclers to sort."},
            {"title": "Prefer Refill Formats", "description": "Concentrated refills reduce weekly household waste."},
            {"title": "Check Local Rules", "description": "Confirm curbside vs commercial composting access."},
        ],
    },
    "slide_3": {
        "heading": "Step-by-Step Transition",
        "steps": [
            {"step_number": 1, "title": "Audit", "description": "Spot your top three weekly disposable wrappers."},
            {"step_number": 2, "title": "Swap", "description": "Choose refillable glass or clean paper alternatives."},
            {"step_number": 3, "title": "Verify", "description": "Follow clear disposal labels consistently."},
        ],
    },
    "slide_4": {
        "heading": "Everyday Benefits",
        "points": [
            {"title": "Less Clutter", "description": "Fewer bulky single-use containers in kitchen bins."},
            {"title": "Smarter Buying", "description": "Transparent material labels guide better choices."},
            {"title": "Lasting Habits", "description": "Small swaps stay manageable for busy families."},
        ],
    },
    "slide_5": {
        "heading": "Start Small Today",
        "closing_message": "Meaningful waste reduction begins with one thoughtful swap.",
        "cta_text": "Discover thoughtful natural products at Little Natura.",
    },
}


class MockAIProvider(AIProvider):
    def __init__(self, fail_ppt: bool = False) -> None:
        self.fail_ppt = fail_ppt

    def generate_json(self, system_prompt: str, user_prompt: str, temperature: float = 0.7) -> dict:
        if "5-slide" in system_prompt or "slide_1" in user_prompt:
            if self.fail_ppt:
                raise RuntimeError("Simulated PPT AI outage")
            return SAMPLE_PPT_DICT
        if "image_prompts" in user_prompt or "art director" in system_prompt:
            return {
                "image_prompts": [
                    {"index": 1, "alt_text": "Eco glass jars", "prompt": "Glass refill jars in natural light"},
                    {"index": 2, "alt_text": "Kraft paper wrap", "prompt": "Minimalist kraft paper packaging on wood"},
                    {"index": 3, "alt_text": "Clean pantry shelf", "prompt": "Organized sustainable pantry containers"},
                ]
            }
        return SAMPLE_ARTICLE_DICT

    def generate_image_bytes(self, prompt: str, size: str = "1024x1024") -> bytes:
        return _make_sample_png_bytes((22, 130, 85))

    def test_connection(self) -> dict:
        return {"connected": True, "provider": "mock", "message": "Mock OK"}


@pytest.fixture()
def client(tmp_path: Path):
    db_path = tmp_path / "test_studio.db"
    test_engine = create_engine(f"sqlite:///{db_path.as_posix()}", connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    with TestingSession() as s:
        init_db_and_seed(s)
        setting = s.query(AIProviderSetting).first()
        storage_root = tmp_path / "Backlink_Content"
        storage_root.mkdir(parents=True, exist_ok=True)
        setting.default_storage_path = str(storage_root)
        s.commit()

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc, storage_root
    app.dependency_overrides.clear()


def test_ssrf_and_blog_html_parsing():
    with pytest.raises(SecurityValidationError):
        validate_external_url("http://127.0.0.1:8000/secret", resolve_dns=False)
    with pytest.raises(SecurityValidationError):
        validate_external_url("http://169.254.169.254/latest/meta-data", resolve_dns=False)
    with pytest.raises(SecurityValidationError):
        validate_external_url("ftp://example.com/file", resolve_dns=False)

    html = """
    <html>
      <head>
        <title>Ignored Site Title</title>
        <link rel="canonical" href="https://example.org/sustainable-packaging" />
      </head>
      <body>
        <nav>Home | About | Contact</nav>
        <article>
          <h1>Sustainable Packaging Guide</h1>
          <h2>Why Material Choices Matter</h2>
          <p>Sustainable packaging reduces household waste and makes recycling easier across communities.</p>
          <p>Switching to refillable glass jars and clean kraft paperboard keeps plastics out of landfills.</p>
          <img src="/images/jars.jpg" alt="Glass jars" />
        </article>
        <footer>Copyright 2026</footer>
      </body>
    </html>
    """
    parsed = parse_blog_html(html, "https://example.org/blog/post-1")
    assert parsed["extracted_title"] == "Sustainable Packaging Guide"
    assert parsed["canonical_url"] == "https://example.org/sustainable-packaging"
    assert "Home | About" not in parsed["extracted_content"]
    assert "Copyright 2026" not in parsed["extracted_content"]
    assert len(parsed["images"]) == 1
    assert parsed["images"][0]["url"] == "https://example.org/images/jars.jpg"

    wix_html = """
    <html><body><article>
      <h1>Wix Post</h1>
      <p>Sample article paragraph with enough text for extraction testing.</p>
      <img src="https://static.wixstatic.com/media/abc123~mv2.png/v1/fill/w_49,h_61,blur_2,enc_avif/abc123~mv2.png" alt="Hero" />
    </article></body></html>
    """
    wix_parsed = parse_blog_html(wix_html, "https://achaani.org/post/demo")
    assert wix_parsed["images"][0]["url"] == "https://static.wixstatic.com/media/abc123~mv2.png"


def test_quality_check_and_word_count():
    article = StructuredArticle(**SAMPLE_ARTICLE_DICT)
    wc = count_article_body_words(article)
    assert 300 <= wc <= 430
    q = evaluate_article_quality(
        article,
        primary_keyword="sustainable packaging",
        source_text="Sustainable packaging reduces household waste.",
    )
    assert q.faq_count == 5
    assert q.keyword_checks["seo_title"] is True
    assert q.keyword_checks["h1"] is True
    assert "No external plagiarism detection API is connected" in q.plagiarism_disclaimer


def test_docx_pptx_pdf_and_storage_generators(tmp_path: Path):
    storage_root = tmp_path / "Backlink_Content"
    storage_root.mkdir()
    check = check_storage_availability(str(storage_root))
    assert check["writable"] is True

    # First generation on date
    f1 = prepare_generation_folders(str(storage_root), "Little Natura")
    assert f1.project_folder.name == "Little_Natura"
    assert f1.article_file.name == "Little_Natura_Article.docx"

    logo_path = tmp_path / "logo.png"
    logo_path.write_bytes(_make_sample_png_bytes((20, 120, 60)))

    img1 = f1.images_dir / "Image_01.png"
    img2 = f1.images_dir / "Image_02.png"
    img3 = f1.images_dir / "Image_03.png"
    for p in (img1, img2, img3):
        p.write_bytes(_make_sample_png_bytes())

    article = StructuredArticle(**SAMPLE_ARTICLE_DICT)
    website_url = "https://littlenatura.com/"
    blog_url = "https://example.org/blog/sustainable-packaging"

    # DOCX verification: image hyperlinks attached directly via OOXML hlinkClick
    docx_path = generate_article_docx(
        article,
        f1.article_file,
        project_name="Little Natura",
        website_url=website_url,
        blog_url=blog_url,
        logo_path=logo_path,
        image_paths=[img1, img2, img3],
    )
    assert docx_path.exists() and docx_path.stat().st_size > 0
    with zipfile.ZipFile(docx_path, "r") as zf:
        doc_xml = zf.read("word/document.xml").decode("utf-8")
        rels_xml = zf.read("word/_rels/document.xml.rels").decode("utf-8")
    assert "hlinkClick" in doc_xml
    assert blog_url in rels_xml
    assert website_url in rels_xml
    assert 'w:shd' not in doc_xml
    assert 'w:color w:val="000000"' in doc_xml
    doc_loaded = Document(str(docx_path))
    assert len(doc_loaded.inline_shapes) == 1
    assert doc_loaded.paragraphs[0].text == article.seo_title
    full_docx_text = "\n".join(p.text for p in doc_loaded.paragraphs)
    assert article.h1 in full_docx_text
    assert "Q: What makes sustainable packaging different from regular plastic? A:" in full_docx_text

    # PPTX verification: exactly 5 slides, logo on every slide, editable text, clickable URLs on slides 1 & 5
    pptx_path = build_presentation_pptx(
        SAMPLE_PPT_DICT,
        f1.ppt_file,
        project_name="Little Natura",
        website_url=website_url,
        blog_url=blog_url,
        logo_path=logo_path,
        image_paths=[img1, img2, img3],
    )
    assert pptx_path.exists()
    prs = Presentation(str(pptx_path))
    assert len(prs.slides) == 5
    for slide in prs.slides:
        pic_shapes = [s for s in slide.shapes if s.shape_type == 13]  # PICTURE
        assert len(pic_shapes) >= 1  # Logo at top of every slide

    # Verify content image on slide 1 has clickable blog_url hyperlink
    s1_pics = [s for s in prs.slides[0].shapes if s.shape_type == 13]
    assert any(p.click_action.hyperlink.address == blog_url for p in s1_pics)

    for slide_idx in (0, 4):
        urls_found = set()
        for shape in prs.slides[slide_idx].shapes:
            if shape.has_text_frame:
                for p in shape.text_frame.paragraphs:
                    for r in p.runs:
                        if r.hyperlink and r.hyperlink.address:
                            urls_found.add(r.hyperlink.address)
        assert website_url in urls_found
        assert blog_url in urls_found

    # PDF verification: exact same article + image URI annotations
    pdf_path = generate_article_pdf(
        article,
        f1.pdf_file,
        project_name="Little Natura",
        website_url=website_url,
        blog_url=blog_url,
        logo_path=logo_path,
        image_paths=[img1, img2, img3],
    )
    assert pdf_path.exists() and pdf_path.stat().st_size > 0
    pdf_bytes = pdf_path.read_bytes()
    assert b"/URI" in pdf_bytes
    assert blog_url.encode("utf-8") in pdf_bytes
    assert website_url.encode("utf-8") in pdf_bytes

    # Second generation on the SAME date must create Generation_02 without overwriting f1
    f2 = prepare_generation_folders(str(storage_root), "Little Natura")
    assert f2.run_folder.name == "Generation_02"
    assert f1.article_file.exists()


def test_full_api_workflow_and_retry(client):
    tc, storage_root = client

    # 1. Seeded 31 projects exist
    resp = tc.get("/api/projects")
    assert resp.status_code == 200
    projects = resp.json()
    assert len(projects) == 31
    names = {p["name"] for p in projects}
    assert {
        "Achaani", "Aindhin", "Little Natura", "Kathaikalam", "Darpan Foundation",
        "Genesis IVF", "Fortune City", "Obc jobs", "Obc rights", "Whatscore", "Quivera",
        "Vibehaus", "tiny joys", "Aadayar cafe", "Ezytalk", "Edf", "CK", "S2A",
        "Vanam", "Sakthi", "Nallorvattam", "Edf tech", "Run", "Help", "School",
        "Triphire", "Growmax", "thalirkids dental", "sriPonnimedical center", "tech", "ksr",
    } == names

    # 2. Create & Edit Project + Upload Logo
    create_resp = tc.post(
        "/api/projects",
        json={
            "name": "Test Brand",
            "website_url": "https://testbrand.example/",
            "description": "Test project",
            "default_keywords": "test, seo",
            "target_audience": "Testers",
            "cta_text": "Try Test Brand today.",
        },
    )
    assert create_resp.status_code == 201
    proj_id = create_resp.json()["id"]

    edit_resp = tc.put(f"/api/projects/{proj_id}", json={"cta_text": "Updated CTA for Test Brand."})
    assert edit_resp.status_code == 200
    assert edit_resp.json()["cta_text"] == "Updated CTA for Test Brand."

    logo_resp = tc.post(
        f"/api/projects/{proj_id}/logo",
        files={"file": ("brand.png", _make_sample_png_bytes(), "image/png")},
    )
    assert logo_resp.status_code == 200
    assert logo_resp.json()["branding"]["logo_url"].startswith("/api/logos/")

    # 3. Prompt Manager: edit + version history + restore
    prompts = tc.get("/api/prompts").json()
    art_prompt = next(p for p in prompts if p["prompt_type"] == "article" and p["is_default"])
    upd_p = tc.put(
        f"/api/prompts/{art_prompt['id']}",
        json={"content": art_prompt["content"] + "\n# Edited note", "change_note": "Added note"},
    )
    assert upd_p.status_code == 200
    assert upd_p.json()["version"] == 2
    assert len(upd_p.json()["versions"]) == 2
    restored = tc.post(f"/api/prompts/{art_prompt['id']}/restore")
    assert restored.status_code == 200
    assert restored.json()["version"] == 3

    # 4. Manual Content Entry
    manual_resp = tc.post(
        "/api/extraction/manual",
        json={
            "project_id": proj_id,
            "blog_url": "https://example.org/source-post",
            "blog_title": "Sustainable Packaging Guide",
            "blog_topic": "Sustainable Packaging",
            "blog_content": "Sustainable packaging helps families reduce household waste cleanly and efficiently.",
            "primary_keyword": "sustainable packaging",
            "secondary_keywords": ["eco living", "refillable jars"],
        },
    )
    assert manual_resp.status_code == 200
    src_id = manual_resp.json()["id"]

    # 5. Draft + Partial Failure on PPT + Retry
    with patch("backend.app.api.routes_generation.get_ai_provider", return_value=MockAIProvider(fail_ppt=True)):
        draft_resp = tc.post(
            "/api/generation/draft",
            json={
                "project_id": proj_id,
                "blog_source_id": src_id,
                "primary_keyword": "sustainable packaging",
                "secondary_keywords": ["eco living"],
                "selected_formats": ["article", "ppt", "image", "pdf", "video"],
            },
        )
        assert draft_resp.status_code == 200
        job_id = draft_resp.json()["id"]

        export_resp = tc.post(
            f"/api/generation/{job_id}/export",
            json={"article": SAMPLE_ARTICLE_DICT},
        )
        assert export_resp.status_code == 200
        job_data = export_resp.json()
        assert job_data["article_status"] == "completed"
        assert job_data["image_status"] == "completed"
        assert job_data["pdf_status"] == "completed"
        assert job_data["ppt_status"] == "failed"
        assert job_data["overall_status"] == "failed"

    # Retry ONLY PPT with healthy provider
    with patch("backend.app.api.routes_generation.get_ai_provider", return_value=MockAIProvider(fail_ppt=False)):
        retry_resp = tc.post(
            f"/api/generation/{job_id}/retry",
            json={"formats": ["ppt"]},
        )
        assert retry_resp.status_code == 200
        retried = retry_resp.json()
        assert retried["ppt_status"] == "completed"
        assert retried["overall_status"] == "completed"

    # 6. Dashboard stats reflect real DB records
    stats = tc.get("/api/dashboard/stats").json()
    assert stats["total_projects"] == 32
    assert stats["total_articles"] == 1
    assert stats["total_ppts"] == 1
    assert stats["total_images"] == 3
    assert stats["total_pdfs"] == 1
    assert stats["total_generated_today"] == 6

    # 7. Path traversal protection on open-folder
    bad_open = tc.post("/api/storage/open-folder", json={"path": r"C:\Windows\System32"})
    assert bad_open.status_code == 403

    # 8. Document and Image Download endpoints
    art_doc = next(d for d in retried["documents"] if d["doc_type"] == "article")
    dl_doc = tc.get(f"/api/generation/documents/{art_doc['id']}/download")
    assert dl_doc.status_code == 200
    assert "attachment" in dl_doc.headers.get("content-disposition", "")
    assert len(dl_doc.content) > 0

    first_img = retried["images"][0]
    dl_img = tc.get(f"/api/generation/images/{first_img['id']}/download")
    assert dl_img.status_code == 200
    assert "attachment" in dl_img.headers.get("content-disposition", "")
    assert len(dl_img.content) > 0

    assert tc.get("/api/generation/documents/99999/download").status_code == 404


def test_firebase_integration(client, tmp_path: Path, monkeypatch):
    tc, _ = client
    from unittest.mock import MagicMock
    import backend.app.core.config as cfg
    import backend.app.services.firebase.firebase_service as fb_svc

    fake_secrets = tmp_path / "secrets"
    fake_env = tmp_path / ".env"
    monkeypatch.setattr(cfg, "ENV_FILE_PATH", fake_env)
    monkeypatch.setattr(fb_svc, "SECRETS_DIR", fake_secrets)
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    monkeypatch.delenv("FIREBASE_CREDENTIALS_PATH", raising=False)
    monkeypatch.delenv("FIREBASE_PROJECT_ID", raising=False)
    monkeypatch.delenv("FIREBASE_STORAGE_BUCKET", raising=False)
    monkeypatch.delenv("FIREBASE_ENABLED", raising=False)
    cfg.get_settings.cache_clear()
    tc.put("/api/firebase/config", json={"firebase_project_id": "", "firebase_storage_bucket": ""})

    # 1. Initial status is disabled and unconfigured
    st = tc.get("/api/firebase/status")
    assert st.status_code == 200
    assert st.json()["firebase_enabled"] is False
    assert st.json()["credentials_configured"] is False

    # 2. Reject invalid JSON upload
    bad_up = tc.post(
        "/api/firebase/upload-credentials",
        files={"file": ("bad.json", b'{"type":"not_service_account"}', "application/json")},
    )
    assert bad_up.status_code == 400

    # 3. Upload valid service account JSON
    valid_sa = json.dumps(
        {
            "type": "service_account",
            "project_id": "demo-backlink-proj",
            "private_key": "-----BEGIN PRIVATE KEY-----\nMOCK\n-----END PRIVATE KEY-----\n",
            "client_email": "firebase-adminsdk@demo-backlink-proj.iam.gserviceaccount.com",
        }
    ).encode("utf-8")
    good_up = tc.post(
        "/api/firebase/upload-credentials",
        files={"file": ("sa.json", valid_sa, "application/json")},
    )
    assert good_up.status_code == 200
    assert good_up.json()["credentials_configured"] is True
    assert good_up.json()["firebase_project_id"] == "demo-backlink-proj"
    assert good_up.json()["firebase_storage_bucket"] == "demo-backlink-proj.firebasestorage.app"

    # 4. Enable Firebase & test/sync with mocked Firestore & Storage
    cfg_resp = tc.put(
        "/api/firebase/config",
        json={"firebase_enabled": True, "firebase_sync_storage": True},
    )
    assert cfg_resp.status_code == 200
    assert cfg_resp.json()["firebase_enabled"] is True

    mock_fs = MagicMock()
    mock_bucket = MagicMock()
    mock_bucket.name = "demo-backlink-proj.firebasestorage.app"
    mock_bucket.exists.return_value = True

    with (
        patch.object(fb_svc, "_get_firebase_app", return_value=MagicMock()),
        patch.object(fb_svc.firestore, "client", return_value=mock_fs),
        patch.object(fb_svc.storage, "bucket", return_value=mock_bucket),
    ):
        test_res = tc.post("/api/firebase/test")
        assert test_res.status_code == 200
        assert test_res.json()["connected"] is True

        sync_res = tc.post("/api/firebase/sync-all")
        assert sync_res.status_code == 200
        assert sync_res.json()["projects_synced"] == 31
        assert sync_res.json()["prompts_synced"] == 3


def test_offline_generation_without_ai(client):
    tc, _ = client

    projects = tc.get("/api/projects").json()
    proj_id = projects[0]["id"]

    manual_resp = tc.post(
        "/api/extraction/manual",
        json={
            "project_id": proj_id,
            "blog_url": "https://example.org/offline-guide",
            "blog_title": "Community Engagement Basics",
            "blog_topic": "Community Engagement",
            "blog_content": (
                "Community engagement grows when local groups communicate clearly and share practical steps.\n\n"
                "Listening sessions and transparent follow-ups help neighbors stay informed and involved over time."
            ),
            "primary_keyword": "community engagement",
            "secondary_keywords": ["local outreach", "neighborhood support"],
        },
    )
    assert manual_resp.status_code == 200
    src_id = manual_resp.json()["id"]

    # Draft WITHOUT AI (no MockAIProvider and no API key required)
    draft_resp = tc.post(
        "/api/generation/draft",
        json={
            "project_id": proj_id,
            "blog_source_id": src_id,
            "primary_keyword": "community engagement",
            "secondary_keywords": ["local outreach"],
            "selected_formats": ["article", "ppt", "image", "pdf", "video"],
            "use_ai": False,
        },
    )
    assert draft_resp.status_code == 200
    draft_data = draft_resp.json()
    job_id = draft_data["id"]
    assert len(draft_data["approved_article"]["faqs"]) == 5

    # Export all 4 formats WITHOUT AI
    export_resp = tc.post(
        f"/api/generation/{job_id}/export",
        json={
            "article": draft_data["approved_article"],
            "use_ai": False,
        },
    )
    assert export_resp.status_code == 200
    exported = export_resp.json()
    assert exported["overall_status"] == "completed"
    assert exported["article_status"] == "completed"
    assert exported["ppt_status"] == "completed"
    assert exported["image_status"] == "completed"
    assert exported["pdf_status"] == "completed"
    assert exported["video_status"] == "completed"
    assert len(exported["images"]) >= 1
    video_doc = next(d for d in exported["documents"] if d["doc_type"] == "video")
    assert Path(video_doc["file_path"]).exists()
    assert Path(video_doc["file_path"]).stat().st_size > 1024

    # Verify generated files exist and PPTX has 5 slides
    ppt_doc = next(d for d in exported["documents"] if d["doc_type"] == "ppt")
    assert Path(ppt_doc["file_path"]).exists()
    prs = Presentation(ppt_doc["file_path"])
    assert len(prs.slides) == 5

    # Verify image_links.txt exists in Images folder
    images_links_txt = Path(exported["output_date_folder"]) / "Images" / "image_links.txt"
    assert images_links_txt.exists()
    assert "Image_01.png" in images_links_txt.read_text(encoding="utf-8")

    # Verify individual document download and Download All (ZIP) endpoint
    article_doc = next(d for d in exported["documents"] if d["doc_type"] == "article")
    dl_resp = tc.get(f"/api/generation/documents/{article_doc['id']}/download")
    assert dl_resp.status_code == 200
    assert len(dl_resp.content) > 1024

    zip_resp = tc.get(f"/api/generation/jobs/{job_id}/download-all")
    assert zip_resp.status_code == 200
    import io, zipfile
    with zipfile.ZipFile(io.BytesIO(zip_resp.content), "r") as zf:
        names = zf.namelist()
        assert any(n.startswith("ARTICLE/") and n.endswith(".docx") for n in names)
        assert any(n.startswith("PPT/") and n.endswith(".pptx") for n in names)
        assert any(n.startswith("PDF/") and n.endswith(".pdf") for n in names)
        assert any(n.startswith("VIDEO/") and n.endswith(".mp4") for n in names)
        assert any(n.startswith("Images/") and n.endswith(".png") for n in names)


def test_project_specific_ppt_templates(client):
    tc, _ = client

    # 1. Existing projects must each have exactly 5 exclusive templates with no shared IDs
    designs_resp = tc.get("/api/projects/ppt-designs")
    assert designs_resp.status_code == 200
    groups = designs_resp.json()
    assert len(groups) >= 2

    all_template_ids: list[str] = []
    for g in groups:
        assert g["total_assigned_templates"] == 5
        assert len(g["templates"]) == 5
        layouts = {t["layout_configuration"]["layout_style"] for t in g["templates"]}
        assert len(layouts) == 5
        all_template_ids.extend(t["template_id"] for t in g["templates"])
    assert len(all_template_ids) == len(set(all_template_ids))

    # 2. Creating a new project automatically creates 5 new exclusive templates
    new_proj = tc.post(
        "/api/projects",
        json={
            "name": "Exclusive Test Brand",
            "website_url": "https://exclusivetest.example.com",
            "description": "Test brand",
            "default_keywords": "exclusive, testing",
            "target_audience": "developers",
            "cta_text": "Learn more",
        },
    )
    assert new_proj.status_code == 201
    new_pid = new_proj.json()["id"]

    groups_after = tc.get("/api/projects/ppt-designs").json()
    new_group = next(g for g in groups_after if g["project_id"] == new_pid)
    assert new_group["total_assigned_templates"] == 5
    new_tpl_ids = {t["template_id"] for t in new_group["templates"]}
    assert new_tpl_ids.isdisjoint(set(all_template_ids))

    # 3. Consecutive PPT generations use only this project's templates and avoid immediate repeat
    src = tc.post(
        "/api/extraction/manual",
        json={
            "project_id": new_pid,
            "blog_url": "https://exclusivetest.example.com/post",
            "blog_title": "Exclusive Design Verification",
            "blog_content": "Testing project-specific PPT templates ensures every presentation stays unique and well-structured.",
            "primary_keyword": "exclusive design",
        },
    ).json()

    used_ids: list[str] = []
    for _ in range(2):
        draft = tc.post(
            "/api/generation/draft",
            json={
                "project_id": new_pid,
                "blog_source_id": src["id"],
                "primary_keyword": "exclusive design",
                "selected_formats": ["ppt"],
                "use_ai": False,
            },
        ).json()
        exp = tc.post(
            f"/api/generation/{draft['id']}/export",
            json={"article": draft["approved_article"], "selected_formats": ["ppt"], "use_ai": False},
        ).json()
        assert exp["ppt_status"] == "completed"
        g_now = next(g for g in tc.get("/api/projects/ppt-designs").json() if g["project_id"] == new_pid)
        assert g_now["last_used_template_id"] in new_tpl_ids
        used_ids.append(g_now["last_used_template_id"])

    assert used_ids[0] != used_ids[1]
