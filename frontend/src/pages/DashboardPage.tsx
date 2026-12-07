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
} from 'lucide-react'
import { extractErrorMessage, getDashboardStats, openFolder } from '../services/api'
import type { DashboardStats } from '../types'
import { StatusBadge } from '../components/StatusBadge'

export const DashboardPage: React.FC = () => {
  const [stats, setStats] = useState<DashboardStats | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const loadStats = async () => {
    setLoading(true)
    setError('')
    try {
      const data = await getDashboardStats()
      setStats(data)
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
    </div>
  )
}
