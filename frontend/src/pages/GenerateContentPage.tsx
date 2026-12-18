import React, { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  AlertCircle,
  CheckCircle2,
  Download,
  ExternalLink,
  FileText,
  FolderOpen,
  Globe,
  Image as ImageIcon,
  Loader2,
  PenLine,
  Presentation,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Upload,
  Video,
} from 'lucide-react'
import { useApp } from '../context/appContextInstance'
import {
  approveAndExport,
  createManualBlog,
  downloadFileFromUrl,
  extractBlog,
  extractErrorMessage,
  generateArticleDraft,
  getDocumentDownloadUrl,
  getDocumentPreviewUrl,
  getGenerationJob,
  getImageDownloadUrl,
  getJobDownloadAllUrl,
  listPrompts,
  openFile,
  openFolder,
  resolveAssetUrl,
  retryGenerationFormats,
  runQualityCheck,
  uploadProjectLogo,
} from '../services/api'
import type {
  BlogSource,
  GenerationJob,
  PromptTemplate,
  QualityCheckResult,
  StructuredArticle,
} from '../types'
import { StatusBadge } from '../components/StatusBadge'

const ALL_FORMATS = ['article', 'ppt', 'image', 'pdf', 'video'] as const

export const GenerateContentPage: React.FC = () => {
  const { projects, selectedProjectId, setSelectedProjectId, selectedProject, refreshProjects, settings } = useApp()
  const [searchParams] = useSearchParams()

  // Input / Extraction state
  const [entryMode, setEntryMode] = useState<'url' | 'manual'>('url')
  const [blogUrl, setBlogUrl] = useState('')
  const [manualTitle, setManualTitle] = useState('')
  const [manualContent, setManualContent] = useState('')

  const [blogSource, setBlogSource] = useState<BlogSource | null>(null)
  const [blogTitle, setBlogTitle] = useState('')
  const [blogTopic, setBlogTopic] = useState('')
  const [blogContent, setBlogContent] = useState('')
  const [primaryKeyword, setPrimaryKeyword] = useState('')
  const [secondaryKeywords, setSecondaryKeywords] = useState('')
  const [targetAudience, setTargetAudience] = useState('')
  const [websiteUrl, setWebsiteUrl] = useState('')

  const [selectedFormats, setSelectedFormats] = useState<string[]>(['article', 'ppt', 'image', 'pdf', 'video'])
  const [videoSource, setVideoSource] = useState<'ppt' | 'youtube'>('ppt')
  const [youtubeUrl, setYoutubeUrl] = useState('')
  const [prompts, setPrompts] = useState<PromptTemplate[]>([])
  const [articlePromptId, setArticlePromptId] = useState<string>('')
  const [pptPromptId, setPptPromptId] = useState<string>('')
  const [imagePromptId, setImagePromptId] = useState<string>('')

  // Draft, Quality, Export state
  const [useAiMode, setUseAiMode] = useState<boolean>(true)
  const [job, setJob] = useState<GenerationJob | null>(null)
  const [article, setArticle] = useState<StructuredArticle | null>(null)
  const [quality, setQuality] = useState<QualityCheckResult | null>(null)

  useEffect(() => {
    if (settings && !settings.api_key_configured) {
      setUseAiMode(false)
    }
  }, [settings])

  const [extracting, setExtracting] = useState(false)
  const [generatingDraft, setGeneratingDraft] = useState(false)
  const [checkingQuality, setCheckingQuality] = useState(false)
  const [exporting, setExporting] = useState(false)
  const [retrying, setRetrying] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  // Sync project defaults when project changes
  useEffect(() => {
    if (selectedProject) {
      setWebsiteUrl(selectedProject.website_url)
      setTargetAudience(selectedProject.target_audience)
      if (!primaryKeyword && selectedProject.default_keywords) {
        const parts = selectedProject.default_keywords.split(',').map((s) => s.trim()).filter(Boolean)
        if (parts.length > 0) {
          setPrimaryKeyword(parts[0])
          setSecondaryKeywords(parts.slice(1).join(', '))
        }
      }
      listPrompts({ project_id: selectedProject.id }).then(setPrompts).catch(() => {})
    }
  }, [selectedProject])

  // Load existing job when ?jobId=... is provided from History/Documents
  useEffect(() => {
    const jid = searchParams.get('jobId')
    if (!jid) return
    getGenerationJob(Number(jid))
      .then((loaded) => {
        setJob(loaded)
        setSelectedProjectId(loaded.project_id)
        setBlogUrl(loaded.blog_url)
        setBlogTitle(loaded.blog_title)
        setPrimaryKeyword(loaded.primary_keyword)
        setSecondaryKeywords(loaded.secondary_keywords.join(', '))
        setTargetAudience(loaded.target_audience)
        setWebsiteUrl(loaded.website_url)
        setSelectedFormats(loaded.selected_formats)
        if (loaded.approved_article) setArticle(loaded.approved_article)
        if (loaded.quality_report) setQuality(loaded.quality_report)
      })
      .catch((err) => setError(extractErrorMessage(err)))
  }, [searchParams, setSelectedProjectId])

  const handleExtract = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedProjectId) {
      setError('Please select a project first.')
      return
    }
    setExtracting(true)
    setError('')
    setNotice('')
    try {
      let src: BlogSource
      if (entryMode === 'url') {
        src = await extractBlog(selectedProjectId, blogUrl)
      } else {
        src = await createManualBlog({
          project_id: selectedProjectId,
          blog_url: blogUrl || websiteUrl,
          blog_title: manualTitle,
          blog_topic: blogTopic || manualTitle,
          blog_content: manualContent,
          primary_keyword: primaryKeyword,
          secondary_keywords: secondaryKeywords.split(',').map((s) => s.trim()).filter(Boolean),
          target_audience: targetAudience,
        })
      }
      setBlogSource(src)
      setBlogTitle(src.extracted_title)
      setBlogTopic(src.extracted_topic)
      setBlogContent(src.extracted_content)
      if (src.keywords.length > 0 && !primaryKeyword) {
        setPrimaryKeyword(src.keywords[0])
        setSecondaryKeywords(src.keywords.slice(1, 5).join(', '))
      }
      setNotice(
        src.is_manual_entry
          ? 'Manual blog content ready for review.'
          : 'Blog content extracted successfully. Review or edit details below before generating.'
      )
    } catch (err) {
      setError(`${extractErrorMessage(err)} You can switch to Manual Content Entry if the site blocks automated requests.`)
    } finally {
      setExtracting(false)
    }
  }

  const toggleFormat = (fmt: string) => {
    setSelectedFormats((prev) => (prev.includes(fmt) ? prev.filter((f) => f !== fmt) : [...prev, fmt]))
  }

  const toggleSelectAll = () => {
    if (selectedFormats.length === ALL_FORMATS.length) {
      setSelectedFormats([])
    } else {
      setSelectedFormats([...ALL_FORMATS])
    }
  }

  const handleLogoOverride = async (file: File | null) => {
    if (!file || !selectedProjectId) return
    try {
      await uploadProjectLogo(selectedProjectId, file)
      await refreshProjects()
      setNotice('Project logo updated for generation.')
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const handleGenerateDraft = async (autoExport = false) => {
    if (!selectedProjectId) return
    setGeneratingDraft(true)
    if (autoExport) setExporting(true)
    setError('')
    setNotice('')
    try {
      let activeSource = blogSource
      if (!activeSource) {
        // Allow direct generation if user pasted manual content without clicking extract first
        if (entryMode === 'manual' && manualTitle.trim() && manualContent.trim()) {
          activeSource = await createManualBlog({
            project_id: selectedProjectId,
            blog_url: blogUrl || websiteUrl,
            blog_title: manualTitle,
            blog_topic: blogTopic || manualTitle,
            blog_content: manualContent,
            primary_keyword: primaryKeyword,
            secondary_keywords: secondaryKeywords.split(',').map((s) => s.trim()).filter(Boolean),
            target_audience: targetAudience,
          })
          setBlogSource(activeSource)
        } else {
          throw new Error('Please extract the blog URL or submit manual content first.')
        }
      }

      const draftJob = await generateArticleDraft({
        project_id: selectedProjectId,
        blog_source_id: activeSource.id,
        blog_title: blogTitle,
        blog_topic: blogTopic,
        blog_content: blogContent,
        primary_keyword: primaryKeyword,
        secondary_keywords: secondaryKeywords.split(',').map((s) => s.trim()).filter(Boolean),
        target_audience: targetAudience,
        website_url: websiteUrl,
        selected_formats: selectedFormats,
        article_prompt_id: articlePromptId ? Number(articlePromptId) : null,
        use_ai: useAiMode,
      })

      setJob(draftJob)
      setArticle(draftJob.approved_article)
      setQuality(draftJob.quality_report)

      if (autoExport && draftJob.approved_article) {
        const exported = await approveAndExport(draftJob.id, {
          article: draftJob.approved_article,
          selected_formats: selectedFormats,
          ppt_prompt_id: pptPromptId ? Number(pptPromptId) : null,
          image_prompt_id: imagePromptId ? Number(imagePromptId) : null,
          use_ai: useAiMode,
          video_source: videoSource,
          youtube_url: youtubeUrl.trim(),
        })
        setJob(exported)
        if (exported.quality_report) setQuality(exported.quality_report)
        if (exported.overall_status === 'completed') {
          setNotice(`All selected files generated and saved in ${exported.output_date_folder}`)
        } else {
          setError(exported.error_message || 'Some formats failed; successful documents were preserved.')
        }
        setTimeout(() => {
          document.getElementById('export-summary')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
        }, 120)
      } else {
        setNotice(
          useAiMode
            ? 'Article draft generated and reviewed. Edit below, then click Approve & Generate Files.'
            : 'Offline draft created without AI. Review and edit below, then click Approve & Generate Files.'
        )
        setTimeout(() => {
          document.getElementById('article-editor')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
        }, 120)
      }
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setGeneratingDraft(false)
      setExporting(false)
    }
  }

  const handleRecheckQuality = async () => {
    if (!article) return
    setCheckingQuality(true)
    setError('')
    try {
      const q = await runQualityCheck(article, primaryKeyword, blogContent)
      setQuality(q)
      setNotice('Quality review updated.')
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setCheckingQuality(false)
    }
  }

  const handleApproveAndExport = async () => {
    if (!job || !article) return
    setExporting(true)
    setError('')
    setNotice('')
    try {
      const exported = await approveAndExport(job.id, {
        article,
        selected_formats: selectedFormats,
        ppt_prompt_id: pptPromptId ? Number(pptPromptId) : null,
        image_prompt_id: imagePromptId ? Number(imagePromptId) : null,
        use_ai: useAiMode,
        video_source: videoSource,
        youtube_url: youtubeUrl.trim(),
      })
      setJob(exported)
      if (exported.quality_report) setQuality(exported.quality_report)
      if (exported.overall_status === 'completed') {
        setNotice(`All selected documents created and verified in ${exported.output_date_folder}`)
      } else {
        setError(exported.error_message || 'Some formats failed; successful documents were preserved. You can retry failed formats below.')
      }
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setExporting(false)
    }
  }

  const handleRetryFailed = async (formatsToRetry: string[]) => {
    if (!job) return
    setRetrying(true)
    setError('')
    try {
      const updated = await retryGenerationFormats(job.id, formatsToRetry, useAiMode, videoSource, youtubeUrl.trim())
      setJob(updated)
      if (updated.overall_status === 'completed') {
        setNotice('Retry succeeded and all selected documents are complete.')
      } else {
        setError(updated.error_message || 'Retry completed with errors.')
      }
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setRetrying(false)
    }
  }

  const handleOpenFolder = async (folderPath: string) => {
    try {
      await openFolder(folderPath)
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const handleOpenFile = async (filePath: string) => {
    try {
      await openFile(filePath)
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const failedFormats = job
    ? ALL_FORMATS.filter((f) => job[`${f}_status` as keyof GenerationJob] === 'failed')
    : []

  return (
    <div className="space-y-6 pb-12">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Generate Content</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Extract a blog URL, review human-quality SEO/AEO/GEO writing, and export Article, PPT, Images, and PDF to your D drive.
        </p>
      </div>

      {error && (
        <div className="p-3.5 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 text-sm flex flex-wrap items-center justify-between gap-2.5">
          <div className="flex items-start gap-2.5">
            <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
            <span>{error}</span>
          </div>
          {useAiMode && (
            <button
              type="button"
              onClick={() => {
                setUseAiMode(false)
                setError('')
              }}
              className="px-3 py-1 rounded-md bg-white dark:bg-slate-900 border border-rose-300 dark:border-rose-700 text-xs font-semibold hover:bg-rose-100 dark:hover:bg-rose-900/40 transition"
            >
              Switch to Without AI
            </button>
          )}
        </div>
      )}
      {notice && (
        <div className="p-3.5 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300 text-sm flex items-start gap-2.5">
          <CheckCircle2 className="w-4 h-4 mt-0.5 shrink-0" />
          <span>{notice}</span>
        </div>
      )}

      {/* STEP 1 & 2: Project, URL Extraction / Manual Entry */}
      <div className="card-surface p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 dark:border-slate-800 pb-4">
          <div>
            <h2 className="font-semibold text-base">1. Project & Blog Source</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Select a project and extract content from a blog URL (or switch to manual entry).
            </p>
          </div>
          <div className="flex gap-1 bg-slate-100 dark:bg-slate-800 p-1 rounded-lg">
            <button
              type="button"
              onClick={() => setEntryMode('url')}
              className={`px-3 py-1.5 rounded-md text-xs font-medium transition ${
                entryMode === 'url' ? 'bg-white dark:bg-slate-900 shadow-sm text-blue-600' : 'text-slate-600 dark:text-slate-300'
              }`}
            >
              Extract Blog URL
            </button>
            <button
              type="button"
              onClick={() => setEntryMode('manual')}
              className={`px-3 py-1.5 rounded-md text-xs font-medium transition ${
                entryMode === 'manual' ? 'bg-white dark:bg-slate-900 shadow-sm text-blue-600' : 'text-slate-600 dark:text-slate-300'
              }`}
            >
              Manual Content Entry
            </button>
          </div>
        </div>

        <form onSubmit={handleExtract} className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-medium mb-1">Project *</label>
              <select
                value={selectedProjectId ?? ''}
                onChange={(e) => setSelectedProjectId(Number(e.target.value))}
                className="input-field"
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Website URL (Auto-populated)</label>
              <input value={websiteUrl} onChange={(e) => setWebsiteUrl(e.target.value)} className="input-field" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Project Logo</label>
              <div className="flex items-center gap-2">
                {selectedProject?.branding.logo_url && (
                  <img
                    src={resolveAssetUrl(selectedProject.branding.logo_url)}
                    alt={selectedProject.name}
                    className="h-9 w-20 rounded border border-slate-200 dark:border-slate-700 bg-white p-0.5 object-contain"
                  />
                )}
                <label className="btn-secondary !px-3 !py-1.5 text-xs cursor-pointer">
                  <Upload className="w-3.5 h-3.5" />
                  <span>Change Logo</span>
                  <input
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    className="hidden"
                    onChange={(e) => handleLogoOverride(e.target.files?.[0] ?? null)}
                  />
                </label>
              </div>
            </div>
          </div>

          {entryMode === 'url' ? (
            <div className="flex flex-col sm:flex-row gap-3">
              <div className="flex-1 relative">
                <Globe className="w-4 h-4 text-slate-400 absolute left-3.5 top-2.5" />
                <input
                  required
                  type="url"
                  value={blogUrl}
                  onChange={(e) => setBlogUrl(e.target.value)}
                  placeholder="https://example.com/blog/your-article-url"
                  className="input-field pl-10"
                />
              </div>
              <button type="submit" disabled={extracting} className="btn-primary shrink-0">
                {extracting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Globe className="w-4 h-4" />}
                <span>{extracting ? 'Extracting...' : 'Extract Content'}</span>
              </button>
            </div>
          ) : (
            <div className="space-y-3">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium mb-1">Blog URL (Reference)</label>
                  <input
                    type="url"
                    value={blogUrl}
                    onChange={(e) => setBlogUrl(e.target.value)}
                    placeholder="https://..."
                    className="input-field"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Blog Title *</label>
                  <input
                    required
                    value={manualTitle}
                    onChange={(e) => setManualTitle(e.target.value)}
                    placeholder="Enter blog title..."
                    className="input-field"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Manual Blog Content *</label>
                <textarea
                  required
                  rows={5}
                  value={manualContent}
                  onChange={(e) => setManualContent(e.target.value)}
                  placeholder="Paste or type the source blog notes/content..."
                  className="input-field"
                />
              </div>
              <button type="submit" disabled={extracting} className="btn-primary">
                Save Manual Content for Preview
              </button>
            </div>
          )}
        </form>

        {/* Extracted Preview & Configuration */}
        {(blogSource || blogContent) && (
          <div className="pt-4 border-t border-slate-200 dark:border-slate-800 space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold">2. Extracted Content Preview & SEO Settings</h3>
              {blogSource?.canonical_url && (
                <a
                  href={blogSource.canonical_url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-xs text-blue-600 hover:underline inline-flex items-center gap-1"
                >
                  <span>Canonical URL</span>
                  <ExternalLink className="w-3 h-3" />
                </a>
              )}
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-xs font-medium mb-1">Blog Title / Topic</label>
                <input value={blogTitle} onChange={(e) => setBlogTitle(e.target.value)} className="input-field" />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Target Audience</label>
                <input value={targetAudience} onChange={(e) => setTargetAudience(e.target.value)} className="input-field" />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Primary Keyword *</label>
                <input value={primaryKeyword} onChange={(e) => setPrimaryKeyword(e.target.value)} className="input-field" />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Secondary Keywords (comma-separated)</label>
                <input value={secondaryKeywords} onChange={(e) => setSecondaryKeywords(e.target.value)} className="input-field" />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium mb-1">Extracted Content (Editable)</label>
              <textarea
                rows={5}
                value={blogContent}
                onChange={(e) => setBlogContent(e.target.value)}
                className="input-field text-xs leading-relaxed"
              />
            </div>

            {blogSource && blogSource.headings.length > 0 && (
              <div className="flex flex-wrap gap-1.5 text-xs">
                <span className="text-slate-500 font-medium">Headings found:</span>
                {blogSource.headings.slice(0, 6).map((h, i) => (
                  <span key={i} className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800">
                    {h}
                  </span>
                ))}
              </div>
            )}

            {/* Document Format Selection */}
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Select Output Formats
                </span>
                <button type="button" onClick={toggleSelectAll} className="text-xs font-medium text-blue-600 hover:underline">
                  {selectedFormats.length === ALL_FORMATS.length ? 'Deselect All' : 'Select All'}
                </button>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
                {[
                  { id: 'article', label: 'Article (DOCX)', icon: FileText },
                  { id: 'ppt', label: 'PPT (5 Slides)', icon: Presentation },
                  { id: 'image', label: 'Images (PNG)', icon: ImageIcon },
                  { id: 'pdf', label: 'PDF (From Article)', icon: FileText },
                  { id: 'video', label: 'Video (MP4)', icon: Video },
                ].map(({ id, label, icon: Icon }) => {
                  const checked = selectedFormats.includes(id)
                  return (
                    <label
                      key={id}
                      className={`flex items-center gap-2.5 p-3 rounded-lg border cursor-pointer transition ${
                        checked
                          ? 'border-blue-500 bg-blue-50/70 dark:bg-blue-950/40 text-blue-700 dark:text-blue-300'
                          : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900'
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleFormat(id)}
                        className="rounded border-slate-300 text-blue-600"
                      />
                      <Icon className="w-4 h-4 shrink-0" />
                      <span className="text-xs font-semibold">{label}</span>
                    </label>
                  )
                })}
              </div>

              {selectedFormats.includes('video') && (
                <div className="space-y-2.5 pt-1">
                  <div className="flex flex-wrap items-center gap-3">
                    <span className="text-[11px] font-semibold text-slate-600 dark:text-slate-300">Video Source:</span>
                    {[
                      { id: 'ppt', label: 'Convert 5-Slide PPT to MP4' },
                      { id: 'youtube', label: 'Download YouTube Video / Channel Match' },
                    ].map((opt) => (
                      <label
                        key={opt.id}
                        className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs cursor-pointer transition ${
                          videoSource === opt.id
                            ? 'border-blue-500 bg-blue-50/70 dark:bg-blue-950/40 text-blue-700 dark:text-blue-300 font-semibold'
                            : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900'
                        }`}
                      >
                        <input
                          type="radio"
                          name="videoSource"
                          checked={videoSource === opt.id}
                          onChange={() => setVideoSource(opt.id as 'ppt' | 'youtube')}
                          className="text-blue-600"
                        />
                        <span>{opt.label}</span>
                      </label>
                    ))}
                  </div>
                  {videoSource === 'youtube' && (
                    <div>
                      <input
                        type="url"
                        value={youtubeUrl}
                        onChange={(e) => setYoutubeUrl(e.target.value)}
                        placeholder="Optional: paste a YouTube video URL or channel URL (@handle) — leave blank to auto-search by topic"
                        className="input-field text-xs"
                      />
                    </div>
                  )}
                </div>
              )}

              {/* Saved Prompt Overrides */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-3 pt-2">
                {(['article', 'ppt', 'image'] as const).map((ptype) => {
                  const list = prompts.filter((p) => p.prompt_type === ptype)
                  const val = ptype === 'article' ? articlePromptId : ptype === 'ppt' ? pptPromptId : imagePromptId
                  const setter =
                    ptype === 'article' ? setArticlePromptId : ptype === 'ppt' ? setPptPromptId : setImagePromptId
                  return (
                    <div key={ptype}>
                      <label className="block text-[11px] font-medium text-slate-500 mb-1 capitalize">
                        {ptype} Prompt Template
                      </label>
                      <select value={val} onChange={(e) => setter(e.target.value)} className="input-field text-xs">
                        <option value="">Auto (Project Override → Global Default)</option>
                        {list.map((t) => (
                          <option key={t.id} value={t.id}>
                            {t.name} (v{t.version})
                          </option>
                        ))}
                      </select>
                    </div>
                  )
                })}
              </div>

              {selectedFormats.includes('video') && (
                <div className="space-y-2.5 pt-1">
                  <div className="flex flex-wrap items-center gap-3">
                    <span className="text-[11px] font-semibold text-slate-600 dark:text-slate-300">Video Source:</span>
                    {[
                      { id: 'ppt', label: 'Convert 5-Slide PPT to MP4' },
                      { id: 'youtube', label: 'Download YouTube Video / Channel Match' },
                    ].map((opt) => (
                      <label
                        key={opt.id}
                        className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs cursor-pointer transition ${
                          videoSource === opt.id
                            ? 'border-blue-500 bg-blue-50/70 dark:bg-blue-950/40 text-blue-700 dark:text-blue-300 font-semibold'
                            : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900'
                        }`}
                      >
                        <input
                          type="radio"
                          name="videoSource"
                          checked={videoSource === opt.id}
                          onChange={() => setVideoSource(opt.id as 'ppt' | 'youtube')}
                          className="text-blue-600"
                        />
                        <span>{opt.label}</span>
                      </label>
                    ))}
                  </div>
                  {videoSource === 'youtube' && (
                    <div>
                      <input
                        type="url"
                        value={youtubeUrl}
                        onChange={(e) => setYoutubeUrl(e.target.value)}
                        placeholder="Optional: paste a YouTube video URL or channel URL (@handle) — leave blank to auto-search by topic"
                        className="input-field text-xs"
                      />
                    </div>
                  )}
                </div>
              )}
            </div>

            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Generation Mode
                </span>
                <div className="flex gap-1 bg-slate-200/70 dark:bg-slate-800 p-1 rounded-lg">
                  <button
                    type="button"
                    onClick={() => setUseAiMode(false)}
                    className={`px-3 py-1 rounded-md text-xs font-medium transition ${
                      !useAiMode
                        ? 'bg-white dark:bg-slate-900 shadow-sm text-emerald-600 dark:text-emerald-400'
                        : 'text-slate-600 dark:text-slate-300'
                    }`}
                  >
                    Without AI (Offline / Free)
                  </button>
                  <button
                    type="button"
                    onClick={() => setUseAiMode(true)}
                    className={`px-3 py-1 rounded-md text-xs font-medium transition ${
                      useAiMode
                        ? 'bg-white dark:bg-slate-900 shadow-sm text-blue-600 dark:text-blue-400'
                        : 'text-slate-600 dark:text-slate-300'
                    }`}
                  >
                    With AI (API Key)
                  </button>
                </div>
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                {useAiMode
                  ? 'Uses your configured AI provider in Settings to write original prose and generate AI images.'
                  : 'Builds an editable article draft from your source content, uses extracted blog or brand-colored visuals, creates a 5-slide PPTX, and exports DOCX & PDF with zero API key.'}
              </p>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3">
              {useAiMode && settings && !settings.api_key_configured ? (
                <div className="text-xs text-amber-700 dark:text-amber-300 bg-amber-50 dark:bg-amber-950/50 border border-amber-200 dark:border-amber-800 px-3 py-2 rounded-lg">
                  AI API key is not configured. Switch to <strong>Without AI</strong> above or{' '}
                  <Link to="/settings" className="font-semibold underline">
                    add your API key in Settings
                  </Link>
                  .
                </div>
              ) : (
                <div />
              )}
              <div className="flex flex-wrap items-center gap-2.5">
                <button
                  type="button"
                  onClick={() => handleGenerateDraft(false)}
                  disabled={
                    generatingDraft ||
                    exporting ||
                    selectedFormats.length === 0 ||
                    (useAiMode && settings ? !settings.api_key_configured : false)
                  }
                  className="btn-secondary px-4 py-2.5"
                >
                  <PenLine className="w-4 h-4" />
                  <span>{useAiMode ? 'Generate Draft & Edit First' : 'Create Draft & Edit First'}</span>
                </button>
                <button
                  type="button"
                  onClick={() => handleGenerateDraft(true)}
                  disabled={
                    generatingDraft ||
                    exporting ||
                    selectedFormats.length === 0 ||
                    (useAiMode && settings ? !settings.api_key_configured : false)
                  }
                  className="btn-primary px-6 py-2.5"
                >
                  {generatingDraft || exporting ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Sparkles className="w-4 h-4" />
                  )}
                  <span>
                    {generatingDraft || exporting
                      ? 'Generating & Saving Files...'
                      : useAiMode
                        ? 'Generate & Save All Files'
                        : 'Generate & Save All Files (Without AI)'}
                  </span>
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* STEP 3: Quality Review & Interactive Article Editor */}
      {article && quality && (
        <div id="article-editor" className="grid grid-cols-1 xl:grid-cols-12 gap-6">
          {/* Article Editor */}
          <div className="xl:col-span-8 card-surface p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 dark:border-slate-800 pb-4">
              <div className="flex items-center gap-2">
                <PenLine className="w-5 h-5 text-blue-600" />
                <div>
                  <h2 className="font-semibold text-base">3. Review & Edit Approved Article</h2>
                  <p className="text-xs text-slate-500 dark:text-slate-400">
                    DOCX, PPT (5 slides), and PDF will all use this exact approved content.
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button type="button" onClick={handleRecheckQuality} disabled={checkingQuality} className="btn-secondary">
                  <RefreshCw className={`w-4 h-4 ${checkingQuality ? 'animate-spin' : ''}`} />
                  <span>Re-check Quality</span>
                </button>
                <button type="button" onClick={handleApproveAndExport} disabled={exporting} className="btn-primary">
                  {exporting ? <Loader2 className="w-4 h-4 animate-spin" /> : <CheckCircle2 className="w-4 h-4" />}
                  <span>{exporting ? 'Generating & Saving...' : 'Approve & Generate Files'}</span>
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <div className="flex justify-between text-xs mb-1">
                  <label className="font-medium">SEO Title</label>
                  <span className={article.seo_title.length > 60 ? 'text-rose-600 font-semibold' : 'text-slate-400'}>
                    {article.seo_title.length}/60
                  </span>
                </div>
                <input
                  value={article.seo_title}
                  onChange={(e) => setArticle({ ...article, seo_title: e.target.value })}
                  className="input-field"
                />
              </div>
              <div>
                <div className="flex justify-between text-xs mb-1">
                  <label className="font-medium">Meta Description</label>
                  <span className={article.meta_description.length > 160 ? 'text-rose-600 font-semibold' : 'text-slate-400'}>
                    {article.meta_description.length}/160
                  </span>
                </div>
                <input
                  value={article.meta_description}
                  onChange={(e) => setArticle({ ...article, meta_description: e.target.value })}
                  className="input-field"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium mb-1">H1 Heading</label>
              <input
                value={article.h1}
                onChange={(e) => setArticle({ ...article, h1: e.target.value })}
                className="input-field font-semibold"
              />
            </div>

            <div>
              <label className="block text-xs font-medium mb-1">Introduction</label>
              <textarea
                rows={3}
                value={article.introduction}
                onChange={(e) => setArticle({ ...article, introduction: e.target.value })}
                className="input-field"
              />
            </div>

            {article.sections.map((sec, sIdx) => (
              <div key={sIdx} className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 space-y-3">
                <div>
                  <label className="block text-[11px] font-semibold uppercase text-slate-500 mb-1">
                    H2 Section {sIdx + 1}
                  </label>
                  <input
                    value={sec.heading}
                    onChange={(e) => {
                      const next = [...article.sections]
                      next[sIdx] = { ...sec, heading: e.target.value }
                      setArticle({ ...article, sections: next })
                    }}
                    className="input-field font-medium"
                  />
                </div>
                <textarea
                  rows={3}
                  value={sec.body}
                  onChange={(e) => {
                    const next = [...article.sections]
                    next[sIdx] = { ...sec, body: e.target.value }
                    setArticle({ ...article, sections: next })
                  }}
                  className="input-field"
                />
                {sec.subsections.map((sub, subIdx) => (
                  <div key={subIdx} className="pl-4 border-l-2 border-blue-400 space-y-2">
                    <input
                      value={sub.heading}
                      onChange={(e) => {
                        const next = [...article.sections]
                        const subs = [...sec.subsections]
                        subs[subIdx] = { ...sub, heading: e.target.value }
                        next[sIdx] = { ...sec, subsections: subs }
                        setArticle({ ...article, sections: next })
                      }}
                      className="input-field text-xs font-semibold"
                    />
                    <textarea
                      rows={2}
                      value={sub.body}
                      onChange={(e) => {
                        const next = [...article.sections]
                        const subs = [...sec.subsections]
                        subs[subIdx] = { ...sub, body: e.target.value }
                        next[sIdx] = { ...sec, subsections: subs }
                        setArticle({ ...article, sections: next })
                      }}
                      className="input-field text-xs"
                    />
                  </div>
                ))}
              </div>
            ))}

            <div>
              <label className="block text-xs font-medium mb-1">Middle Article CTA</label>
              <input
                value={article.middle_cta}
                onChange={(e) => setArticle({ ...article, middle_cta: e.target.value })}
                className="input-field"
              />
            </div>

            <div className="space-y-2.5">
              <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500">
                FAQs ({article.faqs.length})
              </label>
              {article.faqs.map((faq, fIdx) => (
                <div key={fIdx} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 space-y-2">
                  <input
                    value={faq.question}
                    onChange={(e) => {
                      const next = [...article.faqs]
                      next[fIdx] = { ...faq, question: e.target.value }
                      setArticle({ ...article, faqs: next })
                    }}
                    className="input-field text-xs font-semibold"
                  />
                  <textarea
                    rows={2}
                    value={faq.answer}
                    onChange={(e) => {
                      const next = [...article.faqs]
                      next[fIdx] = { ...faq, answer: e.target.value }
                      setArticle({ ...article, faqs: next })
                    }}
                    className="input-field text-xs"
                  />
                </div>
              ))}
            </div>

            <div>
              <label className="block text-xs font-medium mb-1">Conclusion</label>
              <textarea
                rows={3}
                value={article.conclusion}
                onChange={(e) => setArticle({ ...article, conclusion: e.target.value })}
                className="input-field"
              />
            </div>

            <div>
              <label className="block text-xs font-medium mb-1">Tags (comma-separated)</label>
              <input
                value={article.tags.join(', ')}
                onChange={(e) =>
                  setArticle({
                    ...article,
                    tags: e.target.value.split(',').map((t) => t.trim()).filter(Boolean),
                  })
                }
                className="input-field"
              />
            </div>
          </div>

          {/* Quality Review Scorecard */}
          <div className="xl:col-span-4 space-y-4">
            <div className="card-surface p-5 space-y-4 sticky top-20">
              <div className="flex items-center justify-between">
                <h3 className="font-semibold text-base">Quality & Originality Review</h3>
                <span
                  className={`px-2.5 py-1 rounded-full text-xs font-bold ${
                    quality.overall_score >= 75
                      ? 'bg-emerald-100 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300'
                      : 'bg-amber-100 text-amber-700 dark:bg-amber-950 dark:text-amber-300'
                  }`}
                >
                  {quality.overall_score}/100
                </span>
              </div>

              <div className="grid grid-cols-2 gap-2.5 text-xs">
                <div className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/60">
                  <div className="text-slate-500">Body Word Count</div>
                  <div className={`font-bold text-sm ${quality.word_count_in_range ? 'text-emerald-600' : 'text-amber-600'}`}>
                    {quality.body_word_count} words
                  </div>
                  <div className="text-[11px] text-slate-400">Target: {quality.word_count_target}</div>
                </div>
                <div className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/60">
                  <div className="text-slate-500">Readability</div>
                  <div className="font-bold text-sm">{quality.readability_score}</div>
                  <div className="text-[11px] text-slate-400">{quality.readability_label}</div>
                </div>
                <div className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/60">
                  <div className="text-slate-500">Source Overlap</div>
                  <div className="font-bold text-sm">{quality.source_similarity_percent}%</div>
                  <div className="text-[11px] text-slate-400">4-gram similarity</div>
                </div>
                <div className="p-2.5 rounded-lg bg-slate-50 dark:bg-slate-800/60">
                  <div className="text-slate-500">Keyword Density</div>
                  <div className="font-bold text-sm">{quality.keyword_density_percent}%</div>
                  <div className="text-[11px] text-slate-400">FAQs: {quality.faq_count}</div>
                </div>
              </div>

              <div className="space-y-1.5">
                <div className="text-xs font-semibold text-slate-600 dark:text-slate-300">Primary Keyword Placement</div>
                <div className="grid grid-cols-2 gap-1.5 text-xs">
                  {Object.entries(quality.keyword_checks).map(([k, ok]) => (
                    <div key={k} className="flex items-center gap-1.5">
                      <span className={`w-2 h-2 rounded-full ${ok ? 'bg-emerald-500' : 'bg-rose-400'}`} />
                      <span className="capitalize">{k.replace('_', ' ')}</span>
                    </div>
                  ))}
                </div>
              </div>

              {(quality.repetition_warnings.length > 0 ||
                quality.ai_cliche_warnings.length > 0 ||
                quality.factual_consistency_warnings.length > 0) && (
                <div className="p-3 rounded-lg bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 space-y-1 text-xs text-amber-800 dark:text-amber-200">
                  <div className="font-semibold flex items-center gap-1.5">
                    <ShieldAlert className="w-3.5 h-3.5" />
                    <span>Review Notes</span>
                  </div>
                  {[
                    ...quality.ai_cliche_warnings,
                    ...quality.repetition_warnings,
                    ...quality.factual_consistency_warnings,
                  ].map((w, i) => (
                    <div key={i}>• {w}</div>
                  ))}
                </div>
              )}

              <p className="text-[11px] leading-relaxed text-slate-500 dark:text-slate-400 border-t border-slate-100 dark:border-slate-800 pt-3">
                {quality.plagiarism_disclaimer}
              </p>
            </div>
          </div>
        </div>
      )}

      {/* STEP 4: Export Summary & Open Folders */}
      {job && job.output_date_folder && (
        <div id="export-summary" className="card-surface p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-100 dark:border-slate-800 pb-4">
            <div>
              <h2 className="font-semibold text-base">4. Saved Output Summary</h2>
              <p className="text-xs font-mono text-slate-500 dark:text-slate-400 mt-0.5">{job.output_date_folder}</p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={job.article_status} label="Article" />
              <StatusBadge status={job.ppt_status} label="PPT" />
              <StatusBadge status={job.image_status} label="Image" />
              <StatusBadge status={job.pdf_status} label="PDF" />
              <StatusBadge status={job.video_status} label="Video" />
              {failedFormats.length > 0 && (
                <button
                  type="button"
                  onClick={() => handleRetryFailed(failedFormats)}
                  disabled={retrying}
                  className="btn-primary !py-1.5 !px-3 text-xs"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${retrying ? 'animate-spin' : ''}`} />
                  <span>Retry Failed ({failedFormats.join(', ').toUpperCase()})</span>
                </button>
              )}
            </div>
          </div>

          {/* Download All & Open Folder Buttons */}
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => downloadFileFromUrl(getJobDownloadAllUrl(job.id), `${selectedProject?.folder_slug || 'Backlink'}_Documents.zip`).catch((err) => setError(extractErrorMessage(err)))}
              className="btn-primary text-xs"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Download All Documents (ZIP)</span>
            </button>
            {[
              { label: 'Open Project Folder', path: `${job.output_base_folder}\\${selectedProject?.folder_slug || ''}` },
              { label: 'Open Date Folder', path: job.output_date_folder },
              { label: 'Open Article Folder', path: `${job.output_date_folder}\\Article` },
              { label: 'Open PPT Folder', path: `${job.output_date_folder}\\PPT` },
              { label: 'Open Images Folder', path: `${job.output_date_folder}\\Images` },
              { label: 'Open PDF Folder', path: `${job.output_date_folder}\\PDF` },
              { label: 'Open Video Folder', path: `${job.output_date_folder}\\Video` },
            ].map((btn) => (
              <button key={btn.label} type="button" onClick={() => handleOpenFolder(btn.path)} className="btn-secondary text-xs">
                <FolderOpen className="w-3.5 h-3.5 text-blue-600" />
                <span>{btn.label}</span>
              </button>
            ))}
          </div>

          {/* Generated Files List */}
          {job.documents.length > 0 && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {job.documents.map((doc) => (
                <div
                  key={doc.id}
                  className="p-3.5 rounded-lg border border-slate-200 dark:border-slate-800 flex items-center justify-between gap-3"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-semibold text-sm truncate">{doc.file_name}</span>
                      <StatusBadge status={doc.status} />
                    </div>
                    <div className="text-[11px] font-mono text-slate-500 truncate mt-0.5">{doc.file_path}</div>
                  </div>
                  {doc.status === 'completed' && (
                    <div className="flex items-center gap-2 shrink-0">
                      <button
                        type="button"
                        onClick={() => downloadFileFromUrl(getDocumentDownloadUrl(doc.id), doc.file_name).catch((err) => setError(extractErrorMessage(err)))}
                        className="btn-primary !px-3 !py-1.5 text-xs"
                      >
                        <Download className="w-3.5 h-3.5" />
                        <span>Download Document</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          const isLocal = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1'
                          if (isLocal) {
                            handleOpenFile(doc.file_path)
                          } else if (doc.doc_type === 'pdf' || doc.doc_type === 'video') {
                            window.open(getDocumentPreviewUrl(doc.id), '_blank', 'noopener,noreferrer')
                          } else {
                            downloadFileFromUrl(getDocumentDownloadUrl(doc.id), doc.file_name).catch((err) => setError(extractErrorMessage(err)))
                          }
                        }}
                        className="btn-secondary !px-3 !py-1.5 text-xs"
                      >
                        Open File
                      </button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}

          {/* Generated Images Preview */}
          {job.images.length > 0 && (
            <div className="space-y-2">
              <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">Generated Images</div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                {job.images.map((im) => (
                  <div key={im.id} className="rounded-lg border border-slate-200 dark:border-slate-800 overflow-hidden bg-slate-50 dark:bg-slate-950">
                    {im.preview_url ? (
                      <a
                        href={job.blog_url}
                        target="_blank"
                        rel="noreferrer"
                        title={`Open ${job.blog_url}`}
                        className="block"
                      >
                        <img src={resolveAssetUrl(im.preview_url)} alt={im.alt_text} className="w-full h-48 object-contain bg-white hover:opacity-90 transition" />
                      </a>
                    ) : (
                      <div className="h-44 flex items-center justify-center text-xs text-rose-500 p-4 text-center">
                        {im.error_message || 'Image generation failed'}
                      </div>
                    )}
                    <div className="p-2.5 flex items-center justify-between gap-2 text-xs">
                      <span className="font-medium truncate">{im.file_name}</span>
                      <div className="flex items-center gap-2 shrink-0">
                        {im.status === 'completed' && (
                          <button
                            type="button"
                            onClick={() => downloadFileFromUrl(getImageDownloadUrl(im.id), im.file_name).catch((err) => setError(extractErrorMessage(err)))}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded bg-blue-600 hover:bg-blue-700 text-white text-[11px] font-medium"
                          >
                            <Download className="w-3 h-3" />
                            <span>Download</span>
                          </button>
                        )}
                        <StatusBadge status={im.status} />
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
