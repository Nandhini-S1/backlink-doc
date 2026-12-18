import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  Download,
  Edit2,
  Eye,
  FileText,
  FolderOpen,
  RefreshCw,
  Search,
  Trash2,
  X,
} from 'lucide-react'
import { useApp } from '../context/appContextInstance'
import {
  deleteGenerationJob,
  downloadFileFromUrl,
  extractErrorMessage,
  getDocumentDownloadUrl,
  getDocumentPreviewUrl,
  getImageDownloadUrl,
  listGenerationJobs,
  openFile,
  openFolder,
  resolveAssetUrl,
  retryGenerationFormats,
} from '../services/api'
import type { GenerationJob } from '../types'
import { StatusBadge } from '../components/StatusBadge'

interface Props {
  mode: 'documents' | 'history'
}

export const DocumentsAndHistoryPage: React.FC<Props> = ({ mode }) => {
  const { projects } = useApp()
  const navigate = useNavigate()

  const [jobs, setJobs] = useState<GenerationJob[]>([])
  const [loading, setLoading] = useState(true)
  const [projectIdFilter, setProjectIdFilter] = useState<string>('')
  const [dateFilter, setDateFilter] = useState<string>('')
  const [docTypeFilter, setDocTypeFilter] = useState<string>('')
  const [statusFilter, setStatusFilter] = useState<string>('')
  const [searchTerm, setSearchTerm] = useState<string>('')

  const [previewJob, setPreviewJob] = useState<GenerationJob | null>(null)
  const [confirmDelete, setConfirmDelete] = useState<GenerationJob | null>(null)
  const [deleteDiskFiles, setDeleteDiskFiles] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const loadJobs = async () => {
    setLoading(true)
    setError('')
    try {
      const data = await listGenerationJobs({
        project_id: projectIdFilter ? Number(projectIdFilter) : undefined,
        date_str: dateFilter || undefined,
        doc_type: docTypeFilter || undefined,
        status: statusFilter || undefined,
        search: searchTerm || undefined,
      })
      setJobs(data)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadJobs()
  }, [projectIdFilter, dateFilter, docTypeFilter, statusFilter])

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault()
    loadJobs()
  }

  const handleOpenFolder = async (path: string) => {
    if (!path) return
    try {
      const res = await openFolder(path)
      setNotice(res.message)
      setTimeout(() => setNotice(''), 3000)
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const handleOpenFile = async (path: string) => {
    try {
      await openFile(path)
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const handleRegenerate = async (job: GenerationJob) => {
    const failed = ['article', 'ppt', 'image', 'pdf'].filter(
      (f) => job[`${f}_status` as keyof GenerationJob] === 'failed'
    )
    const targetFormats = failed.length > 0 ? failed : job.selected_formats
    try {
      await retryGenerationFormats(job.id, targetFormats)
      setNotice(`Regenerated ${targetFormats.join(', ').toUpperCase()} for "${job.blog_title}".`)
      await loadJobs()
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const handleDelete = async () => {
    if (!confirmDelete) return
    try {
      await deleteGenerationJob(confirmDelete.id, deleteDiskFiles)
      setConfirmDelete(null)
      setDeleteDiskFiles(false)
      setNotice('Generation record removed.')
      await loadJobs()
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">
            {mode === 'documents' ? 'Generated Documents' : 'Generation History'}
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            {mode === 'documents'
              ? 'Preview, open, edit, regenerate, or manage exported DOCX, PPTX, Image, and PDF files.'
              : 'Audit generation runs, inspect per-format statuses, and retry failed tasks.'}
          </p>
        </div>
        <button onClick={loadJobs} className="btn-secondary">
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          <span>Refresh</span>
        </button>
      </div>

      {error && (
        <div className="p-3.5 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 text-sm">
          {error}
        </div>
      )}
      {notice && (
        <div className="p-3.5 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300 text-sm">
          {notice}
        </div>
      )}

      {/* Filters */}
      <form onSubmit={handleSearch} className="card-surface p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
        <div className="lg:col-span-2 relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search blog title or URL..."
            className="input-field pl-9"
          />
        </div>
        <select value={projectIdFilter} onChange={(e) => setProjectIdFilter(e.target.value)} className="input-field">
          <option value="">All Projects</option>
          {projects.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
        <input
          type="date"
          value={dateFilter}
          onChange={(e) => setDateFilter(e.target.value)}
          className="input-field"
        />
        <select value={docTypeFilter} onChange={(e) => setDocTypeFilter(e.target.value)} className="input-field">
          <option value="">All Formats</option>
          <option value="article">Article (DOCX)</option>
          <option value="ppt">PPT (PPTX)</option>
          <option value="image">Images</option>
          <option value="pdf">PDF</option>
        </select>
        <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="input-field">
          <option value="">All Statuses</option>
          <option value="completed">Completed</option>
          <option value="processing">Processing</option>
          <option value="failed">Failed</option>
        </select>
      </form>

      {/* Table */}
      <div className="card-surface overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs uppercase text-slate-500 dark:text-slate-400">
              <tr>
                <th className="px-4 py-3 font-medium">Project Name</th>
                <th className="px-4 py-3 font-medium">Blog Title</th>
                <th className="px-4 py-3 font-medium">Generated Date</th>
                <th className="px-4 py-3 font-medium">Article</th>
                <th className="px-4 py-3 font-medium">PPT</th>
                <th className="px-4 py-3 font-medium">Image</th>
                <th className="px-4 py-3 font-medium">PDF</th>
                <th className="px-4 py-3 font-medium">Folder Location</th>
                <th className="px-4 py-3 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {jobs.length === 0 && (
                <tr>
                  <td colSpan={9} className="px-5 py-10 text-center text-slate-500 dark:text-slate-400">
                    No matching generation records found.
                  </td>
                </tr>
              )}
              {jobs.map((job) => (
                <tr key={job.id} className="hover:bg-slate-50/60 dark:hover:bg-slate-800/40 transition">
                  <td className="px-4 py-3.5 font-medium whitespace-nowrap">{job.project_name}</td>
                  <td className="px-4 py-3.5 max-w-[220px]">
                    <div className="font-medium truncate" title={job.blog_title}>
                      {job.blog_title || 'Untitled'}
                    </div>
                    <div className="text-[11px] text-slate-400 truncate">{job.blog_url}</div>
                  </td>
                  <td className="px-4 py-3.5 whitespace-nowrap text-xs text-slate-500 dark:text-slate-400">
                    {new Date(job.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3.5"><StatusBadge status={job.article_status} /></td>
                  <td className="px-4 py-3.5"><StatusBadge status={job.ppt_status} /></td>
                  <td className="px-4 py-3.5"><StatusBadge status={job.image_status} /></td>
                  <td className="px-4 py-3.5"><StatusBadge status={job.pdf_status} /></td>
                  <td className="px-4 py-3.5 max-w-[180px] truncate font-mono text-xs text-slate-500" title={job.output_date_folder}>
                    {job.output_date_folder || 'Draft only'}
                  </td>
                  <td className="px-4 py-3.5 text-right whitespace-nowrap">
                    <div className="inline-flex items-center gap-1">
                      {job.documents
                        .filter((d) => d.status === 'completed' && ['article', 'ppt', 'pdf'].includes(d.doc_type))
                        .map((d) => (
                          <a
                            key={d.id}
                            href={getDocumentDownloadUrl(d.id)}
                            download={d.file_name}
                            className="inline-flex items-center gap-1 px-2 py-1 rounded bg-blue-50 dark:bg-blue-950/50 text-blue-700 dark:text-blue-300 hover:bg-blue-100 text-[11px] font-semibold uppercase"
                            title={`Download ${d.file_name}`}
                          >
                            <Download className="w-3 h-3" />
                            <span>{d.doc_type === 'article' ? 'DOCX' : d.doc_type.toUpperCase()}</span>
                          </a>
                        ))}
                      <button
                        onClick={() => setPreviewJob(job)}
                        className="p-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300"
                        title="Preview & Download All"
                      >
                        <Eye className="w-4 h-4" />
                      </button>
                      <button
                        onClick={() => navigate(`/generate?jobId=${job.id}`)}
                        className="p-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300"
                        title="Edit Article"
                      >
                        <Edit2 className="w-4 h-4" />
                      </button>
                      <button
                        onClick={() => handleRegenerate(job)}
                        className="p-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800 text-blue-600"
                        title="Regenerate / Retry"
                      >
                        <RefreshCw className="w-4 h-4" />
                      </button>
                      {job.output_date_folder && (
                        <button
                          onClick={() => handleOpenFolder(job.output_date_folder)}
                          className="p-1.5 rounded hover:bg-slate-100 dark:hover:bg-slate-800 text-emerald-600"
                          title="Open Folder"
                        >
                          <FolderOpen className="w-4 h-4" />
                        </button>
                      )}
                      <button
                        onClick={() => setConfirmDelete(job)}
                        className="p-1.5 rounded hover:bg-rose-50 dark:hover:bg-rose-950/50 text-rose-500"
                        title="Delete"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Preview Modal */}
      {previewJob && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="card-surface w-full max-w-3xl max-h-[90vh] overflow-y-auto p-6 space-y-5">
            <div className="flex items-start justify-between gap-4 border-b border-slate-100 dark:border-slate-800 pb-3">
              <div>
                <h2 className="text-lg font-bold">{previewJob.blog_title}</h2>
                <p className="text-xs text-slate-500">{previewJob.project_name} • {previewJob.blog_url}</p>
              </div>
              <button onClick={() => setPreviewJob(null)} className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800">
                <X className="w-5 h-5" />
              </button>
            </div>

            {previewJob.documents.length > 0 && (
              <div className="space-y-2">
                <div className="text-xs font-semibold uppercase text-slate-500">Generated Files</div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  {previewJob.documents.map((d) => (
                    <div key={d.id} className="p-3 rounded-lg border border-slate-200 dark:border-slate-800 flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2 min-w-0">
                        <FileText className="w-4 h-4 text-blue-600 shrink-0" />
                        <span className="text-xs font-medium truncate">{d.file_name}</span>
                      </div>
                      {d.status === 'completed' && (
                        <div className="flex items-center gap-1.5 shrink-0">
                          <button
                            type="button"
                            onClick={() => downloadFileFromUrl(getDocumentDownloadUrl(d.id), d.file_name).catch((err) => setError(extractErrorMessage(err)))}
                            className="btn-primary !px-2.5 !py-1 text-xs"
                          >
                            <Download className="w-3 h-3" />
                            <span>Download</span>
                          </button>
                          <button
                            onClick={() => {
                              const isLocal = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1'
                              if (isLocal) {
                                handleOpenFile(d.file_path)
                              } else if (d.doc_type === 'pdf' || d.doc_type === 'video') {
                                window.open(getDocumentPreviewUrl(d.id), '_blank', 'noopener,noreferrer')
                              } else {
                                downloadFileFromUrl(getDocumentDownloadUrl(d.id), d.file_name).catch((err) => setError(extractErrorMessage(err)))
                              }
                            }}
                            className="btn-secondary !px-2.5 !py-1 text-xs"
                          >
                            Open
                          </button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {previewJob.images.length > 0 && (
              <div className="grid grid-cols-3 gap-3">
                {previewJob.images.map((im) =>
                  im.preview_url ? (
                    <div key={im.id} className="rounded-lg border border-slate-200 dark:border-slate-800 overflow-hidden">
                      <a
                        href={previewJob.blog_url}
                        target="_blank"
                        rel="noreferrer"
                        title={`Open ${previewJob.blog_url}`}
                        className="block"
                      >
                        <img
                          src={resolveAssetUrl(im.preview_url)}
                          alt={im.alt_text}
                          className="h-28 w-full object-contain bg-white hover:opacity-90 transition"
                        />
                      </a>
                      <div className="p-1.5 flex items-center justify-between text-[11px]">
                        <span className="truncate font-medium">{im.file_name}</span>
                        <button
                          type="button"
                          onClick={() => downloadFileFromUrl(getImageDownloadUrl(im.id), im.file_name).catch((err) => setError(extractErrorMessage(err)))}
                          className="text-blue-600 hover:underline font-semibold inline-flex items-center gap-0.5 shrink-0"
                        >
                          <Download className="w-3 h-3" />
                          <span>Save</span>
                        </button>
                      </div>
                    </div>
                  ) : null
                )}
              </div>
            )}

            {previewJob.approved_article && (
              <div className="space-y-2 text-sm bg-slate-50 dark:bg-slate-950 p-4 rounded-xl border border-slate-200 dark:border-slate-800">
                <div className="text-xs text-slate-500">SEO Title: {previewJob.approved_article.seo_title}</div>
                <h3 className="text-base font-bold">{previewJob.approved_article.h1}</h3>
                <p className="text-slate-700 dark:text-slate-300">{previewJob.approved_article.introduction}</p>
                {previewJob.approved_article.sections.map((sec, idx) => (
                  <div key={idx} className="pt-2">
                    <h4 className="font-semibold">{sec.heading}</h4>
                    <p className="text-slate-600 dark:text-slate-400 text-xs mt-0.5">{sec.body}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Delete Modal */}
      {confirmDelete && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="card-surface w-full max-w-md p-6 space-y-4">
            <h3 className="text-lg font-bold">Delete Generation Record?</h3>
            <p className="text-sm text-slate-600 dark:text-slate-300">
              Remove <strong>{confirmDelete.blog_title}</strong> from history?
            </p>
            <label className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={deleteDiskFiles}
                onChange={(e) => setDeleteDiskFiles(e.target.checked)}
                className="rounded border-slate-300"
              />
              <span>Also delete generated files in {confirmDelete.output_date_folder || 'output folder'}</span>
            </label>
            <div className="flex justify-end gap-3">
              <button onClick={() => setConfirmDelete(null)} className="btn-secondary">
                Cancel
              </button>
              <button
                onClick={handleDelete}
                className="px-4 py-2 rounded-lg bg-rose-600 hover:bg-rose-700 text-white text-sm font-medium"
              >
                Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
