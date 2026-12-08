import React from 'react'
import { NavLink, Outlet } from 'react-router-dom'
import {
  AlertTriangle,
  FileCheck2,
  FolderKanban,
  History,
  LayoutDashboard,
  Moon,
  Settings,
  Sparkles,
  Sun,
  Wand2,
} from 'lucide-react'
import { useApp } from '../context/appContextInstance'
import { resolveAssetUrl } from '../services/api'

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/generate', label: 'Generate Content', icon: Sparkles },
  { to: '/projects', label: 'Projects', icon: FolderKanban },
  { to: '/prompts', label: 'Prompt Manager', icon: Wand2 },
  { to: '/documents', label: 'Generated Documents', icon: FileCheck2 },
  { to: '/history', label: 'Generation History', icon: History },
  { to: '/settings', label: 'Settings', icon: Settings },
]

export const AppLayout: React.FC = () => {
  const {
    projects,
    selectedProjectId,
    setSelectedProjectId,
    selectedProject,
    theme,
    toggleTheme,
    backendConnected,
    settings,
  } = useApp()

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      {/* Sidebar */}
      <aside className="w-64 shrink-0 border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 flex flex-col">
        <div className="h-16 px-5 flex items-center gap-3 border-b border-slate-200 dark:border-slate-800">
          <div className="h-9 w-9 rounded-lg bg-blue-600 text-white flex items-center justify-center font-bold text-sm shadow-sm">
            BC
          </div>
          <div className="leading-tight">
            <div className="font-semibold text-sm tracking-tight">Backlink Content</div>
            <div className="text-xs text-slate-500 dark:text-slate-400">Studio</div>
          </div>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${
                  isActive
                    ? 'bg-blue-50 text-blue-700 dark:bg-blue-950/60 dark:text-blue-300'
                    : 'text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800/70'
                }`
              }
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="p-4 border-t border-slate-200 dark:border-slate-800 text-xs space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-slate-500 dark:text-slate-400">Backend API</span>
            <span
              className={`inline-flex items-center gap-1.5 font-medium ${
                backendConnected ? 'text-emerald-600 dark:text-emerald-400' : 'text-amber-600 dark:text-amber-400'
              }`}
            >
              <span
                className={`w-2 h-2 rounded-full ${backendConnected ? 'bg-emerald-500' : 'bg-amber-500'}`}
              />
              {backendConnected ? 'Connected' : 'Connecting'}
            </span>
          </div>
          {settings && (
            <div className="text-[11px] text-slate-500 dark:text-slate-400 truncate" title={settings.default_storage_path}>
              Storage: {settings.default_storage_path}
            </div>
          )}
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Header */}
        <header className="h-16 px-6 border-b border-slate-200 dark:border-slate-800 bg-white/90 dark:bg-slate-900/90 backdrop-blur flex items-center justify-between gap-4 sticky top-0 z-20">
          <div className="flex items-center gap-3 min-w-0">
            <label className="text-xs font-medium uppercase tracking-wider text-slate-500 dark:text-slate-400 hidden sm:inline">
              Active Project
            </label>
            <div className="flex items-center gap-2.5">
              {selectedProject?.branding.logo_url && (
                <img
                  src={resolveAssetUrl(selectedProject.branding.logo_url)}
                  alt={selectedProject.name}
                  className="h-7 w-auto rounded border border-slate-200 dark:border-slate-700 bg-white px-1 object-contain"
                />
              )}
              <select
                value={selectedProjectId ?? ''}
                onChange={(e) => setSelectedProjectId(e.target.value ? Number(e.target.value) : null)}
                className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-1.5 text-sm font-medium focus:outline-none focus:ring-2 focus:ring-blue-500/40"
              >
                {projects.length === 0 && <option value="">No projects found</option>}
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>
            </div>
            {selectedProject && (
              <span className="hidden md:inline text-xs text-slate-500 dark:text-slate-400 truncate">
                {selectedProject.website_url}
              </span>
            )}
          </div>

          <div className="flex items-center gap-3">
            {settings && !settings.api_key_configured && (
              <NavLink
                to="/settings"
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-amber-50 dark:bg-amber-950/50 border border-amber-200 dark:border-amber-800 text-amber-700 dark:text-amber-300 text-xs font-medium hover:bg-amber-100 transition"
              >
                <AlertTriangle className="w-3.5 h-3.5" />
                <span>API Key Required</span>
              </NavLink>
            )}

            <button
              onClick={toggleTheme}
              title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}
              className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition"
            >
              {theme === 'dark' ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-slate-600" />}
            </button>
          </div>
        </header>

        {/* Page Content */}
        <main className="flex-1 p-6 max-w-7xl w-full mx-auto">
          {!backendConnected && (
            <div className="mb-5 p-4 rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 text-amber-800 dark:text-amber-200 text-sm flex flex-wrap items-center justify-between gap-3">
              <div>
                <strong>Backend API is not connected yet</strong> (`http://127.0.0.1:8000`). Make sure{' '}
                <code className="font-mono text-xs px-1.5 py-0.5 rounded bg-amber-100 dark:bg-amber-900">
                  .\start_backend.bat
                </code>{' '}
                (or <code className="font-mono text-xs px-1.5 py-0.5 rounded bg-amber-100 dark:bg-amber-900">.\start_application.bat</code>) is running. Retrying automatically...
              </div>
            </div>
          )}
          <Outlet />
        </main>
      </div>
    </div>
  )
}
