import React, { useState } from 'react'
import { Edit2, ExternalLink, Plus, Trash2, Upload, X } from 'lucide-react'
import { useApp } from '../context/appContextInstance'
import {
  createProject,
  deleteProject,
  extractErrorMessage,
  resolveAssetUrl,
  updateProject,
  uploadProjectLogo,
} from '../services/api'
import type { Project } from '../types'

interface ProjectFormState {
  name: string
  website_url: string
  description: string
  default_keywords: string
  target_audience: string
  cta_text: string
  ai_writing_instructions: string
  primary_color: string
  secondary_color: string
  accent_color: string
}

const EMPTY_FORM: ProjectFormState = {
  name: '',
  website_url: 'https://',
  description: '',
  default_keywords: '',
  target_audience: '',
  cta_text: '',
  ai_writing_instructions: '',
  primary_color: '#2563EB',
  secondary_color: '#0F172A',
  accent_color: '#10B981',
}

export const ProjectsPage: React.FC = () => {
  const { projects, refreshProjects } = useApp()
  const [modalOpen, setModalOpen] = useState(false)
  const [editing, setEditing] = useState<Project | null>(null)
  const [form, setForm] = useState<ProjectFormState>(EMPTY_FORM)
  const [logoFile, setLogoFile] = useState<File | null>(null)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [confirmDelete, setConfirmDelete] = useState<Project | null>(null)

  const openCreate = () => {
    setEditing(null)
    setForm(EMPTY_FORM)
    setLogoFile(null)
    setError('')
    setModalOpen(true)
  }

  const openEdit = (p: Project) => {
    setEditing(p)
    setForm({
      name: p.name,
      website_url: p.website_url,
      description: p.description,
      default_keywords: p.default_keywords,
      target_audience: p.target_audience,
      cta_text: p.cta_text,
      ai_writing_instructions: p.ai_writing_instructions,
      primary_color: p.branding.primary_color,
      secondary_color: p.branding.secondary_color,
      accent_color: p.branding.accent_color,
    })
    setLogoFile(null)
    setError('')
    setModalOpen(true)
  }

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    setError('')
    try {
      let saved: Project
      if (editing) {
        saved = await updateProject(editing.id, { ...form })
      } else {
        saved = await createProject({ ...form })
      }
      if (logoFile) {
        await uploadProjectLogo(saved.id, logoFile)
      }
      await refreshProjects()
      setModalOpen(false)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  const handleDelete = async () => {
    if (!confirmDelete) return
    try {
      await deleteProject(confirmDelete.id)
      await refreshProjects()
      setConfirmDelete(null)
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Projects</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Manage brand logos, colors, audiences, keywords, CTAs, and AI instructions per website.
          </p>
        </div>
        <button onClick={openCreate} className="btn-primary">
          <Plus className="w-4 h-4" />
          <span>Add Project</span>
        </button>
      </div>

      {error && !modalOpen && (
        <div className="p-3.5 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 text-sm">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
        {projects.map((p) => (
          <div key={p.id} className="card-surface p-5 flex flex-col justify-between gap-4">
            <div className="space-y-3">
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3 min-w-0">
                  {p.branding.logo_url ? (
                    <img
                      src={`${resolveAssetUrl(p.branding.logo_url)}?v=${encodeURIComponent(p.updated_at)}`}
                      alt={p.name}
                      className="h-11 w-24 rounded-lg border border-slate-200 dark:border-slate-700 bg-white p-1 object-contain shrink-0"
                    />
                  ) : (
                    <div
                      className="h-11 w-11 rounded-lg flex items-center justify-center text-white font-bold shrink-0"
                      style={{ backgroundColor: p.branding.primary_color }}
                    >
                      {p.name.slice(0, 2).toUpperCase()}
                    </div>
                  )}
                  <div className="min-w-0">
                    <h3 className="font-semibold text-base truncate">{p.name}</h3>
                    <a
                      href={p.website_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-xs text-blue-600 hover:underline truncate max-w-full"
                    >
                      <span className="truncate">{p.website_url}</span>
                      <ExternalLink className="w-3 h-3 shrink-0" />
                    </a>
                  </div>
                </div>
                <div className="flex items-center gap-1 shrink-0">
                  <button
                    onClick={() => openEdit(p)}
                    className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-500"
                    title="Edit Project"
                  >
                    <Edit2 className="w-4 h-4" />
                  </button>
                  <button
                    onClick={() => setConfirmDelete(p)}
                    className="p-1.5 rounded-lg hover:bg-rose-50 dark:hover:bg-rose-950/50 text-rose-500"
                    title="Delete Project"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>

              <p className="text-xs text-slate-600 dark:text-slate-300 line-clamp-2">
                {p.description || 'No description configured.'}
              </p>

              <div className="text-xs space-y-1 text-slate-500 dark:text-slate-400">
                <div>
                  <span className="font-medium text-slate-700 dark:text-slate-200">Audience:</span>{' '}
                  {p.target_audience || '—'}
                </div>
                <div>
                  <span className="font-medium text-slate-700 dark:text-slate-200">Keywords:</span>{' '}
                  {p.default_keywords || '—'}
                </div>
                <div className="truncate">
                  <span className="font-medium text-slate-700 dark:text-slate-200">CTA:</span>{' '}
                  {p.cta_text || '—'}
                </div>
              </div>
            </div>

            <div className="pt-3 border-t border-slate-100 dark:border-slate-800 flex items-center justify-between text-xs">
              <div className="flex items-center gap-1.5">
                <span className="text-slate-400">Brand:</span>
                {[p.branding.primary_color, p.branding.secondary_color, p.branding.accent_color].map((col, idx) => (
                  <span
                    key={idx}
                    className="w-4 h-4 rounded-full border border-slate-300 dark:border-slate-600"
                    style={{ backgroundColor: col }}
                    title={col}
                  />
                ))}
              </div>
              <span className="text-slate-400">Folder: {p.folder_slug}</span>
            </div>
          </div>
        ))}
      </div>

      {/* Create/Edit Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="card-surface w-full max-w-2xl max-h-[90vh] overflow-y-auto p-6 space-y-5">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold">{editing ? `Edit ${editing.name}` : 'Create New Project'}</h2>
              <button onClick={() => setModalOpen(false)} className="p-1.5 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800">
                <X className="w-5 h-5" />
              </button>
            </div>

            {error && (
              <div className="p-3 rounded-lg bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 text-sm">
                {error}
              </div>
            )}

            <form onSubmit={handleSave} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium mb-1">Project Name *</label>
                  <input
                    required
                    value={form.name}
                    onChange={(e) => setForm({ ...form, name: e.target.value })}
                    className="input-field"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Website URL *</label>
                  <input
                    required
                    type="url"
                    value={form.website_url}
                    onChange={(e) => setForm({ ...form, website_url: e.target.value })}
                    className="input-field"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium mb-1">Project Description</label>
                <textarea
                  rows={2}
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  className="input-field"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-medium mb-1">Default Keywords (comma-separated)</label>
                  <input
                    value={form.default_keywords}
                    onChange={(e) => setForm({ ...form, default_keywords: e.target.value })}
                    className="input-field"
                  />
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Target Audience</label>
                  <input
                    value={form.target_audience}
                    onChange={(e) => setForm({ ...form, target_audience: e.target.value })}
                    className="input-field"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium mb-1">Project-Specific CTA Text</label>
                <input
                  value={form.cta_text}
                  onChange={(e) => setForm({ ...form, cta_text: e.target.value })}
                  className="input-field"
                />
              </div>

              <div>
                <label className="block text-xs font-medium mb-1">Project-Specific AI Writing Instructions</label>
                <textarea
                  rows={2}
                  value={form.ai_writing_instructions}
                  onChange={(e) => setForm({ ...form, ai_writing_instructions: e.target.value })}
                  className="input-field"
                />
              </div>

              <div className="grid grid-cols-3 gap-4">
                <div>
                  <label className="block text-xs font-medium mb-1">Primary Color</label>
                  <div className="flex items-center gap-2">
                    <input
                      type="color"
                      value={form.primary_color}
                      onChange={(e) => setForm({ ...form, primary_color: e.target.value })}
                      className="h-9 w-12 rounded border border-slate-300 cursor-pointer"
                    />
                    <input
                      value={form.primary_color}
                      onChange={(e) => setForm({ ...form, primary_color: e.target.value })}
                      className="input-field"
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Secondary Color</label>
                  <div className="flex items-center gap-2">
                    <input
                      type="color"
                      value={form.secondary_color}
                      onChange={(e) => setForm({ ...form, secondary_color: e.target.value })}
                      className="h-9 w-12 rounded border border-slate-300 cursor-pointer"
                    />
                    <input
                      value={form.secondary_color}
                      onChange={(e) => setForm({ ...form, secondary_color: e.target.value })}
                      className="input-field"
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-xs font-medium mb-1">Accent Color</label>
                  <div className="flex items-center gap-2">
                    <input
                      type="color"
                      value={form.accent_color}
                      onChange={(e) => setForm({ ...form, accent_color: e.target.value })}
                      className="h-9 w-12 rounded border border-slate-300 cursor-pointer"
                    />
                    <input
                      value={form.accent_color}
                      onChange={(e) => setForm({ ...form, accent_color: e.target.value })}
                      className="input-field"
                    />
                  </div>
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium mb-1">Upload Project Logo (PNG/JPG/WEBP)</label>
                <label className="flex items-center gap-3 px-4 py-3 rounded-lg border border-dashed border-slate-300 dark:border-slate-700 cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/50 transition text-sm">
                  <Upload className="w-4 h-4 text-slate-500" />
                  <span className="text-slate-600 dark:text-slate-300">
                    {logoFile ? logoFile.name : 'Choose a logo file to upload...'}
                  </span>
                  <input
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    className="hidden"
                    onChange={(e) => setLogoFile(e.target.files?.[0] ?? null)}
                  />
                </label>
              </div>

              <div className="flex justify-end gap-3 pt-2">
                <button type="button" onClick={() => setModalOpen(false)} className="btn-secondary">
                  Cancel
                </button>
                <button type="submit" disabled={saving} className="btn-primary">
                  {saving ? 'Saving...' : editing ? 'Save Changes' : 'Create Project'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Delete Confirmation Modal */}
      {confirmDelete && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="card-surface w-full max-w-md p-6 space-y-4">
            <h3 className="text-lg font-bold">Delete Project?</h3>
            <p className="text-sm text-slate-600 dark:text-slate-300">
              Are you sure you want to delete <strong>{confirmDelete.name}</strong>? Existing generated files on your D drive will not be deleted, but project history in the database will be removed.
            </p>
            <div className="flex justify-end gap-3">
              <button onClick={() => setConfirmDelete(null)} className="btn-secondary">
                Cancel
              </button>
              <button
                onClick={handleDelete}
                className="px-4 py-2 rounded-lg bg-rose-600 hover:bg-rose-700 text-white text-sm font-medium"
              >
                Delete Project
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
