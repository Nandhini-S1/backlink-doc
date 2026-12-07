# Backlink Content Studio

**Backlink Content Studio** is a local-first Windows desktop web application for generating human-quality SEO/AEO/GEO backlink submission packages from a blog URL—producing editable **Word (DOCX)** articles, **5-slide PowerPoint (PPTX)** presentations, **AI-generated PNG images**, and **PDF** exports organized automatically into project-wise and date-wise folders on your `D:\` drive.

---

## Features

- **Real-time Dashboard**: Database-backed metrics for projects, articles, PPTs, images, PDFs, daily totals, and recent activity with one-click **Open Folder**.
- **Project Management**: Pre-seeded with 7 projects (`Achaani`, `Aindhin`, `Little Natura`, `Kathaikalam`, `Darpan Foundation`, `Genesis IVF`, `Fortune City`). Supports custom logos, brand colors, target audiences, keywords, CTAs, and AI writing instructions.
- **Safe Blog URL Extraction**: SSRF-protected `httpx` + `BeautifulSoup` extraction of titles, canonical URLs, headings, main content, images, and keywords—plus **Manual Content Entry** when a site blocks scraping.
- **Human-Quality Editorial Workflow**:
  - ~350–400 word body target (excluding SEO metadata, tags, and labels).
  - SEO Title (≤ 60 chars), Meta Description (≤ 160 chars), H1, intro + immediate Website hyperlink, H2/H3 body, Middle CTA, 5 AEO/GEO FAQs, conclusion, Website/Source Blog links, and tags.
  - Local Quality & Originality Review (readability, keyword placement/density, repetition detection, AI cliché check, source overlap %, factual number check, and clear local-check disclaimer).
  - Interactive manual editor before final export.
- **Document Generators**:
  - **Word (`.docx`)**: Editable text with 2–3 inserted images, each directly hyperlinked (`<a:hlinkClick>`) to the original blog URL.
  - **PowerPoint (`.pptx`)**: Exactly 5 editable, video-friendly slides generated from the approved article, featuring the project logo at the top of every slide and clickable Website & Source Blog URLs on Slides 1 and 5.
  - **Images (`.png`)**: 3 separate text-free editorial visuals saved in `Images/`.
  - **PDF (`.pdf`)**: Converted directly from the exact approved article (no separate AI rewrite), preserving headings, hyperlinks, and hyperlinked images.
- **Prompt Manager**: Edit, save with version history, restore defaults, preview placeholders, and configure project-specific prompt overrides for Article, PPT, and Image templates.
- **Automatic `D:\Backlink_Content\` Folder Organization**:
  ```text
  D:\Backlink_Content\
      <Project_Name>\
          <DD-MM-YYYY>\
              Article\<Project>_Article.docx
              PPT\<Project>_Presentation.pptx
              Images\Image_01.png ... Image_03.png
              PDF\<Project>_Article.pdf
              Source\blog_content.txt
              Metadata\generation_metadata.json
  ```
  Multiple generations for the same project on the same day automatically create `Generation_02\`, `Generation_03\`, etc., preserving prior files.

---

## Prerequisites

- **Windows 10 / 11**
- **Python 3.11+**
- **Node.js 18+** & **npm**
- **OpenAI API Key** (or an OpenAI-compatible API endpoint)

---

## Installation & Setup

1. **Configure Environment Variables**:
   Copy `.env.example` to `.env` and add your OpenAI API key:
   ```bat
   copy .env.example .env
   ```
   Edit `.env`:
   ```env
   OPENAI_API_KEY=sk-your-key-here
   DEFAULT_STORAGE_PATH=D:\Backlink_Content
   ```
   *(You can also enter or update the API key and test the connection directly from the **Settings** page in the UI. Keys are written only to `.env`—never stored in SQLite or frontend code.)*

2. **Install Backend Dependencies**:
   ```bat
   python -m venv .venv
   .venv\Scripts\pip install -r requirements.txt
   ```

3. **Install Frontend Dependencies**:
   ```bat
   cd frontend
   npm install
   cd ..
   ```

---

## Running on Windows

Double-click or run:
```bat
start_application.bat
```
This starts:
- FastAPI Backend on `http://127.0.0.1:8000`
- React + Vite Frontend on `http://localhost:5173`

Or run them separately with `start_backend.bat` and `start_frontend.bat`.

---

## Running Automated Tests

Run the backend and document-generation test suite:
```bat
.venv\Scripts\python.exe -m pytest -v
```

Verify the frontend TypeScript & Vite production build:
```bat
cd frontend
npm run build
```
