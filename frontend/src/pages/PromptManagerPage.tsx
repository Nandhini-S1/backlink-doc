import React, { useEffect, useState } from 'react'
import { Eye, History as HistoryIcon, Plus, RotateCcw, Save, Trash2 } from 'lucide-react'
import { useApp } from '../context/appContextInstance'
import {
  createPrompt,
  deletePrompt,
  extractErrorMessage,
  listPrompts,
  previewPrompt,
  restorePrompt,
  updatePrompt,
} from '../services/api'
import type { PromptTemplate } from '../types'

const PLACEHOLDERS = [
  '{{project_name}}',
  '{{website_url}}',
  '{{blog_url}}',
  '{{blog_title}}',
  '{{blog_content}}',
  '{{primary_keyword}}',
  '{{secondary_keywords}}',
  '{{target_audience}}',
  '{{brand_colours}}',
  '{{logo_path}}',
  '{{cta_text}}',
]

export const PromptManagerPage: React.FC = () => {
  const { projects, selectedProjectId } = useApp()
  const [prompts, setPrompts] = useState<PromptTemplate[]>([])
  const [selectedPrompt, setSelectedPrompt] = useState<PromptTemplate | null>(null)
  const [typeFilter, setTypeFilter] = useState<'all' | 'article' | 'ppt' | 'image'>('all')

  const [editName, setEditName] = useState('')
  const [editContent, setEditContent] = useState('')
  const [changeNote, setChangeNote] = useState('Updated prompt instructions')
  const [previewText, setPreviewText] = useState('')
  const [showCreate, setShowCreate] = useState(false)
  const [newName, setNewName] = useState('')
  const [newType, setNewType] = useState<'article' | 'ppt' | 'image'>('article')
  const [newProjectId, setNewProjectId] = useState<string>('')

  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  const loadPrompts = async (keepId?: number) => {
    try {
      const data = await listPrompts(typeFilter === 'all' ? undefined : { prompt_type: typeFilter })
      setPrompts(data)
      const target = (keepId && data.find((p) => p.id === keepId)) || data[0] || null
      if (target) {
        setSelectedPrompt(target)
        setEditName(target.name)
        setEditContent(target.content)
      } else {
        setSelectedPrompt(null)
      }
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  useEffect(() => {
    loadPrompts()
  }, [typeFilter])

  const selectTemplate = (tpl: PromptTemplate) => {
    setSelectedPrompt(tpl)
    setEditName(tpl.name)
    setEditContent(tpl.content)
    setPreviewText('')
    setMessage('')
    setError('')
  }

  const handleSave = async () => {
    if (!selectedPrompt) return
    setSaving(true)
    setError('')
    setMessage('')
    try {
      const updated = await updatePrompt(selectedPrompt.id, {
        name: editName,
        content: editContent,
        change_note: changeNote,
      })
      setMessage(`Saved v${updated.version} successfully.`)
      await loadPrompts(updated.id)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  const handleRestore = async () => {
    if (!selectedPrompt) return
    setSaving(true)
    setError('')
    try {
      const restored = await restorePrompt(selectedPrompt.id)
      setMessage(`Restored default prompt (v${restored.version}).`)
      await loadPrompts(restored.id)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  const handlePreview = async () => {
    setError('')
    try {
      const res = await previewPrompt({
        content: editContent,
        project_id: selectedPrompt?.project_id ?? selectedProjectId,
      })
      setPreviewText(res.rendered_prompt)
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const handleCreateTemplate = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    setError('')
    try {
      const baseDefault = prompts.find((p) => p.prompt_type === newType && p.is_default)
      const created = await createPrompt({
        name: newName,
        prompt_type: newType,
        content: baseDefault?.content || editContent || 'Write content for {{project_name}}',
        project_id: newProjectId ? Number(newProjectId) : null,
        is_active: true,
      })
      setShowCreate(false)
      setNewName('')
      await loadPrompts(created.id)
      setMessage(`Created template "${created.name}".`)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  const handleDelete = async () => {
    if (!selectedPrompt || selectedPrompt.is_default) return
    try {
      await deletePrompt(selectedPrompt.id)
      setMessage('Template deleted.')
      await loadPrompts()
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Prompt Manager</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Customize Article, PPT, and Image prompt templates with global defaults, project overrides, and version history. PDF automatically uses the approved Article.
          </p>
        </div>
        <button onClick={() => setShowCreate(true)} className="btn-primary">
          <Plus className="w-4 h-4" />
          <span>New Prompt Template</span>
        </button>
      </div>

      {error && (
        <div className="p-3.5 rounded-lg bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 text-sm">
          {error}
        </div>
      )}
      {message && (
        <div className="p-3.5 rounded-lg bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300 text-sm">
          {message}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left List */}
        <div className="lg:col-span-4 space-y-4">
          <div className="flex gap-1.5 bg-slate-100 dark:bg-slate-900 p-1 rounded-lg border border-slate-200 dark:border-slate-800">
            {(['all', 'article', 'ppt', 'image'] as const).map((t) => (
              <button
                key={t}
                onClick={() => setTypeFilter(t)}
                className={`flex-1 py-1.5 rounded-md text-xs font-medium capitalize transition ${
                  typeFilter === t
                    ? 'bg-white dark:bg-slate-800 shadow-sm text-blue-600 dark:text-blue-400'
                    : 'text-slate-600 dark:text-slate-400'
                }`}
              >
                {t}
              </button>
            ))}
          </div>

          <div className="space-y-2">
            {prompts.map((tpl) => (
              <button
                key={tpl.id}
                onClick={() => selectTemplate(tpl)}
                className={`w-full text-left p-3.5 rounded-xl border transition ${
                  selectedPrompt?.id === tpl.id
                    ? 'border-blue-500 bg-blue-50/60 dark:bg-blue-950/40'
                    : 'card-surface hover:border-slate-300 dark:hover:border-slate-700'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-sm truncate">{tpl.name}</span>
                  <span className="px-2 py-0.5 rounded text-[11px] font-medium uppercase bg-slate-100 dark:bg-slate-800">
                    {tpl.prompt_type}
                  </span>
                </div>
                <div className="mt-1.5 flex items-center justify-between text-xs text-slate-500 dark:text-slate-400">
                  <span>{tpl.project_name ? `Override: ${tpl.project_name}` : 'Global Template'}</span>
                  <span>v{tpl.version}</span>
                </div>
              </button>
            ))}
          </div>
        </div>

        {/* Right Editor */}
        <div className="lg:col-span-8 space-y-5">
          {selectedPrompt ? (
            <div className="card-surface p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex-1 min-w-[200px]">
                  <label className="block text-xs font-medium mb-1">Template Name</label>
                  <input value={editName} onChange={(e) => setEditName(e.target.value)} className="input-field" />
                </div>
                <div className="flex items-center gap-2 pt-4">
                  <button onClick={handlePreview} className="btn-secondary">
                    <Eye className="w-4 h-4" />
                    <span>Preview</span>
                  </button>
                  <button onClick={handleRestore} className="btn-secondary" disabled={saving}>
                    <RotateCcw className="w-4 h-4" />
                    <span>Restore Default</span>
                  </button>
                  {!selectedPrompt.is_default && (
                    <button onClick={handleDelete} className="btn-secondary text-rose-600">
                      <Trash2 className="w-4 h-4" />
                    </button>
                  )}
                  <button onClick={handleSave} className="btn-primary" disabled={saving}>
                    <Save className="w-4 h-4" />
                    <span>{saving ? 'Saving...' : 'Save Prompt'}</span>
                  </button>
                </div>
              </div>

              <div>
                <div className="text-xs font-medium text-slate-500 dark:text-slate-400 mb-1.5">
                  Click a placeholder to append it:
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {PLACEHOLDERS.map((ph) => (
                    <button
                      key={ph}
                      type="button"
                      onClick={() => setEditContent((c) => `${c}\n${ph}`)}
                      className="px-2 py-1 rounded bg-slate-100 dark:bg-slate-800 hover:bg-blue-100 dark:hover:bg-blue-900/50 text-xs font-mono transition"
                    >
                      {ph}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label className="block text-xs font-medium mb-1">Prompt Content</label>
                <textarea
                  rows={14}
                  value={editContent}
                  onChange={(e) => setEditContent(e.target.value)}
                  className="input-field font-mono text-xs leading-relaxed"
                />
              </div>

              <div>
                <label className="block text-xs font-medium mb-1">Version Change Note</label>
                <input
                  value={changeNote}
                  onChange={(e) => setChangeNote(e.target.value)}
                  className="input-field"
                />
              </div>

              {previewText && (
                <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-950 border border-slate-200 dark:border-slate-800 space-y-2">
                  <div className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Rendered Prompt Preview
                  </div>
                  <pre className="whitespace-pre-wrap text-xs font-mono text-slate-700 dark:text-slate-300 max-h-64 overflow-y-auto">
                    {previewText}
                  </pre>
                </div>
              )}

              {/* Version History */}
              <div className="pt-4 border-t border-slate-200 dark:border-slate-800 space-y-2">
                <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <HistoryIcon className="w-3.5 h-3.5" />
                  <span>Version History ({selectedPrompt.versions.length})</span>
                </div>
                <div className="max-h-44 overflow-y-auto divide-y divide-slate-100 dark:divide-slate-800">
                  {selectedPrompt.versions.map((v) => (
                    <div key={v.id} className="py-2 flex items-center justify-between gap-3 text-xs">
                      <div>
                        <span className="font-semibold">v{v.version_number}</span> — {v.change_note}
                        <span className="text-slate-400 ml-2">{new Date(v.created_at).toLocaleString()}</span>
                      </div>
                      <button
                        onClick={() => setEditContent(v.content)}
                        className="text-blue-600 hover:underline font-medium"
                      >
                        Load into Editor
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <div className="card-surface p-10 text-center text-slate-500">Select a prompt template to edit.</div>
          )}
        </div>
      </div>

      {showCreate && (
        <div className="fixed inset-0 z-50 bg-black/50 backdrop-blur-sm flex items-center justify-center p-4">
          <form onSubmit={handleCreateTemplate} className="card-surface w-full max-w-md p-6 space-y-4">
            <h3 className="text-lg font-bold">New Prompt Template</h3>
            <div>
              <label className="block text-xs font-medium mb-1">Template Name *</label>
              <input required value={newName} onChange={(e) => setNewName(e.target.value)} className="input-field" />
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Prompt Type</label>
              <select
                value={newType}
                onChange={(e) => setNewType(e.target.value as 'article' | 'ppt' | 'image')}
                className="input-field"
              >
                <option value="article">Article Prompt</option>
                <option value="ppt">PPT Prompt</option>
                <option value="image">Image Prompt</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Project Override (optional)</label>
              <select value={newProjectId} onChange={(e) => setNewProjectId(e.target.value)} className="input-field">
                <option value="">Global Template (All Projects)</option>
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="flex justify-end gap-3 pt-2">
              <button type="button" onClick={() => setShowCreate(false)} className="btn-secondary">
                Cancel
              </button>
              <button type="submit" disabled={saving} className="btn-primary">
                Create Template
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  )
}
