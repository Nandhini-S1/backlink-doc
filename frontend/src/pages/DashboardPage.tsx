import React, { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  CalendarCheck2,
  FileText,
  FolderKanban,
  FolderOpen,
  Image as ImageIcon,
  Presentation,
  FileType2,
  Sparkles,
  RefreshCw,
  Eye,
  X,
} from 'lucide-react'
import { extractErrorMessage, getDashboardStats, listProjectPptDesigns, openFolder } from '../services/api'
import type { DashboardStats, ProjectPptDesignsGroup, ProjectPptTemplateItem } from '../types'
import { StatusBadge } from '../components/StatusBadge'

export const DashboardPage: React.FC = () => {
  const [stats, setStats] = useState<DashboardStats | null>(null)
  const [pptDesigns, setPptDesigns] = useState<ProjectPptDesignsGroup[]>([])
  const [selectedDesignProjId, setSelectedDesignProjId] = useState<number | null>(null)
  const [previewTpl, setPreviewTpl] = useState<ProjectPptTemplateItem | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const loadStats = async () => {
    setLoading(true)
    setError('')
    try {
      const [data, designs] = await Promise.all([
        getDashboardStats(),
        listProjectPptDesigns().catch(() => [] as ProjectPptDesignsGroup[]),
      ])
      setStats(data)
      setPptDesigns(designs)
      if (designs.length > 0 && !selectedDesignProjId) {
        setSelectedDesignProjId(designs[0].project_id)
      }
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadStats()
  }, [])

  const handleOpenFolder = async (path: string) => {
    if (!path) return
    try {
      const res = await openFolder(path)
      setNotice(res.message)
      setTimeout(() => setNotice(''), 3500)
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const statCards = [
    {
      label: 'Total Projects',
      value: stats?.total_projects ?? 0,
      icon: FolderKanban,
      color: 'text-blue-600 bg-blue-50 dark:bg-blue-950/60 dark:text-blue-400',
    },
    {
      label: 'Articles Generated',
      value: stats?.total_articles ?? 0,
      icon: FileText,
      color: 'text-indigo-600 bg-indigo-50 dark:bg-indigo-950/60 dark:text-indigo-400',
    },
    {
      label: 'PPTs Generated',
      value: stats?.total_ppts ?? 0,
      icon: Presentation,
      color: 'text-violet-600 bg-violet-50 dark:bg-violet-950/60 dark:text-violet-400',
    },
    {
      label: 'Images Generated',
      value: stats?.total_images ?? 0,
      icon: ImageIcon,
      color: 'text-emerald-600 bg-emerald-50 dark:bg-emerald-950/60 dark:text-emerald-400',
    },
    {
      label: 'PDFs Generated',
      value: stats?.total_pdfs ?? 0,
      icon: FileType2,
      color: 'text-rose-600 bg-rose-50 dark:bg-rose-950/60 dark:text-rose-400',
    },
    {
      label: 'Generated Today',
      value: stats?.total_generated_today ?? 0,
      icon: CalendarCheck2,
      color: 'text-amber-600 bg-amber-50 dark:bg-amber-950/60 dark:text-amber-400',
    },
  ]

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Dashboard</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Live database metrics and recent SEO backlink generation activity.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button onClick={loadStats} className="btn-secondary" disabled={loading}>
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            <span>Refresh</span>
          </button>
          <Link to="/generate" className="btn-primary">
            <Sparkles className="w-4 h-4" />
            <span>Generate Content</span>
          </Link>
        </div>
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

      {/* Stats Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-4">
        {statCards.map(({ label, value, icon: Icon, color }) => (
          <div key={label} className="card-surface p-4 flex items-center gap-3.5">
            <div className={`p-2.5 rounded-lg shrink-0 ${color}`}>
              <Icon className="w-5 h-5" />
            </div>
            <div className="min-w-0">
              <div className="text-xs font-medium text-slate-500 dark:text-slate-400 truncate">{label}</div>
              <div className="text-2xl font-bold mt-0.5">{loading && !stats ? '—' : value}</div>
            </div>
          </div>
        ))}
      </div>

      {/* Recent Activity */}
      <div className="card-surface overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-200 dark:border-slate-800 flex items-center justify-between">
          <h2 className="font-semibold text-base">Recent Activity</h2>
          <Link to="/history" className="text-xs font-medium text-blue-600 hover:underline">
            View Full History
          </Link>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs uppercase text-slate-500 dark:text-slate-400">
              <tr>
                <th className="px-5 py-3 font-medium">Project Name</th>
                <th className="px-5 py-3 font-medium">Blog Title</th>
                <th className="px-5 py-3 font-medium">Generation Date</th>
                <th className="px-5 py-3 font-medium">Document Types</th>
                <th className="px-5 py-3 font-medium">Status</th>
                <th className="px-5 py-3 font-medium text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
              {(!stats?.recent_activity || stats.recent_activity.length === 0) && (
                <tr>
                  <td colSpan={6} className="px-5 py-10 text-center text-slate-500 dark:text-slate-400">
                    No generations recorded yet. Click <span className="font-medium text-blue-600">Generate Content</span> to create your first backlink package.
                  </td>
                </tr>
              )}
              {(stats?.recent_activity || []).map((job) => (
                <tr key={job.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40 transition">
                  <td className="px-5 py-3.5 font-medium whitespace-nowrap">{job.project_name}</td>
                  <td className="px-5 py-3.5 max-w-xs truncate" title={job.blog_title}>
                    {job.blog_title || job.blog_url}
                  </td>
                  <td className="px-5 py-3.5 whitespace-nowrap text-slate-500 dark:text-slate-400">
                    {new Date(job.created_at).toLocaleString()}
                  </td>
                  <td className="px-5 py-3.5">
                    <div className="flex flex-wrap gap-1.5">
                      {job.selected_formats.map((fmt) => (
                        <span
                          key={fmt}
                          className="px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-xs font-medium uppercase"
                        >
                          {fmt}
                        </span>
                      ))}
                    </div>
                  </td>
                  <td className="px-5 py-3.5">
                    <StatusBadge status={job.overall_status} />
                  </td>
                  <td className="px-5 py-3.5 text-right whitespace-nowrap">
                    {job.output_date_folder ? (
                      <button
                        onClick={() => handleOpenFolder(job.output_date_folder)}
                        className="btn-secondary !px-2.5 !py-1.5 text-xs"
                      >
                        <FolderOpen className="w-3.5 h-3.5" />
                        <span>Open Folder</span>
                      </button>
                    ) : (
                      <Link to="/generate" className="text-xs text-blue-600 hover:underline">
                        Resume Draft
                      </Link>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Project PPT Designs Section */}
      {pptDesigns.length > 0 && (() => {
        const activeGroup = pptDesigns.find((g) => g.project_id === selectedDesignProjId) || pptDesigns[0]
        return (
          <div className="card overflow-hidden">
            <div className="px-5 py-4 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="font-semibold text-base">Project PPT Designs (5 Exclusive Templates per Project)</h3>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Each project owns 5 unique, non-shared PPT layouts. Random selection picks only from the selected project&apos;s pool.
                </p>
              </div>
              <select
                value={activeGroup.project_id}
                onChange={(e) => setSelectedDesignProjId(Number(e.target.value))}
                className="input-field !w-auto text-xs font-medium"
              >
                {pptDesigns.map((g) => (
                  <option key={g.project_id} value={g.project_id}>
                    {g.project_name}
                  </option>
                ))}
              </select>
            </div>

            <div className="p-5 space-y-4">
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
                <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <div className="text-slate-500">Project Name</div>
                  <div className="font-semibold text-sm mt-0.5">{activeGroup.project_name}</div>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <div className="text-slate-500">Total Assigned Templates</div>
                  <div className="font-semibold text-sm mt-0.5">{activeGroup.total_assigned_templates}</div>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <div className="text-slate-500">Total PPTs Generated</div>
                  <div className="font-semibold text-sm mt-0.5">{activeGroup.total_ppts_generated}</div>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 dark:bg-slate-900 border border-slate-200 dark:border-slate-800">
                  <div className="text-slate-500">Previously Used Design</div>
                  <div className="font-semibold text-xs mt-0.5 truncate" title={activeGroup.last_used_template_name || 'None yet'}>
                    {activeGroup.last_used_template_name || 'None yet'}
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
                {activeGroup.templates.map((tpl) => {
                  const dc = tpl.design_configuration || {}
                  const lc = tpl.layout_configuration || {}
                  const isLast = activeGroup.last_used_template_id === tpl.template_id
                  return (
                    <div
                      key={tpl.template_id}
                      className={`rounded-xl border p-3 flex flex-col justify-between gap-3 ${
                        isLast ? 'border-blue-500 ring-1 ring-blue-500/30' : 'border-slate-200 dark:border-slate-800'
                      }`}
                      style={{ backgroundColor: dc.bg_content || '#F8FAFC' }}
                    >
                      <div className="space-y-2">
                        <div
                          className="h-14 rounded-lg border p-2 flex flex-col justify-between"
                          style={{
                            backgroundColor: dc.bg_hero || '#EFF6FF',
                            borderColor: dc.card_border || '#BFDBFE',
                          }}
                        >
                          <div className="h-1.5 w-12 rounded" style={{ backgroundColor: dc.primary || '#2563EB' }} />
                          <div className="flex items-center justify-between">
                            <span className="text-[10px] font-bold truncate" style={{ color: dc.text_hero || '#0F172A' }}>
                              {lc.layout_style?.replace(/_/g, ' ')}
                            </span>
                            <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: dc.accent || '#10B981' }} />
                          </div>
                        </div>
                        <div className="text-xs font-semibold text-slate-900 line-clamp-2">{tpl.template_name}</div>
                        <div className="text-[10px] font-mono text-slate-500 truncate">{tpl.template_id}</div>
                        <div className="text-[10px] text-slate-600">
                          Fonts: {dc.font_title} / {dc.font_body}
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => setPreviewTpl(tpl)}
                        className="btn-secondary !py-1.5 !px-2.5 text-xs w-full justify-center"
                      >
                        <Eye className="w-3.5 h-3.5" />
                        <span>Preview</span>
                      </button>
                    </div>
                  )
                })}
              </div>
            </div>
          </div>
        )
      })()}

      {/* Design Preview Modal */}
      {previewTpl && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-center justify-center p-4">
          <div className="bg-white dark:bg-slate-900 rounded-2xl max-w-3xl w-full p-5 space-y-4 border border-slate-200 dark:border-slate-800 shadow-xl">
            <div className="flex items-center justify-between">
              <div>
                <h4 className="font-semibold text-base">{previewTpl.template_name}</h4>
                <div className="text-xs font-mono text-slate-500">{previewTpl.template_id}</div>
              </div>
              <button type="button" onClick={() => setPreviewTpl(null)} className="btn-secondary !p-1.5">
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-5 gap-2.5">
              {(['slide_1', 'slide_2', 'slide_3', 'slide_4', 'slide_5'] as const).map((sKey, idx) => {
                const dc = previewTpl.design_configuration || {}
                const lc = previewTpl.layout_configuration || {}
                const isHero = idx === 0 || idx === 4
                return (
                  <div
                    key={sKey}
                    className="rounded-lg border p-2.5 h-28 flex flex-col justify-between"
                    style={{
                      backgroundColor: isHero ? dc.bg_hero : dc.bg_content,
                      borderColor: dc.card_border || '#CBD5E1',
                    }}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-[10px] font-bold" style={{ color: dc.primary }}>
                        SLIDE {idx + 1}
                      </span>
                      <span className="h-2 w-2 rounded-full" style={{ backgroundColor: dc.accent }} />
                    </div>
                    <div className="text-[11px] font-semibold text-slate-800 capitalize">
                      {(lc[sKey] || '').replace(/_/g, ' ')}
                    </div>
                    <div className="h-1.5 w-full rounded" style={{ backgroundColor: dc.primary, opacity: 0.25 }} />
                  </div>
                )
              })}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
