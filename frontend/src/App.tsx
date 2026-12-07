import React from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AppProvider } from './context/AppContext'
import { AppLayout } from './layouts/AppLayout'
import { DashboardPage } from './pages/DashboardPage'
import { GenerateContentPage } from './pages/GenerateContentPage'
import { ProjectsPage } from './pages/ProjectsPage'
import { PromptManagerPage } from './pages/PromptManagerPage'
import { DocumentsAndHistoryPage } from './pages/DocumentsAndHistoryPage'
import { SettingsPage } from './pages/SettingsPage'

class ErrorBoundary extends React.Component<
  { children: React.ReactNode },
  { hasError: boolean; message: string }
> {
  constructor(props: { children: React.ReactNode }) {
    super(props)
    this.state = { hasError: false, message: '' }
  }

  static getDerivedStateFromError(error: Error) {
    return { hasError: true, message: error.message }
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen flex items-center justify-center bg-slate-50 dark:bg-slate-950 p-6">
          <div className="card-surface max-w-md w-full p-6 space-y-3 text-center">
            <h2 className="text-lg font-bold text-rose-600">Application Error</h2>
            <p className="text-sm text-slate-600 dark:text-slate-300">{this.state.message}</p>
            <button onClick={() => window.location.reload()} className="btn-primary mx-auto">
              Reload Application
            </button>
          </div>
        </div>
      )
    }
    return this.props.children
  }
}

export const App: React.FC = () => {
  return (
    <ErrorBoundary>
      <AppProvider>
        <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
          <Routes>
            <Route path="/" element={<AppLayout />}>
              <Route index element={<DashboardPage />} />
              <Route path="generate" element={<GenerateContentPage />} />
              <Route path="projects" element={<ProjectsPage />} />
              <Route path="prompts" element={<PromptManagerPage />} />
              <Route path="documents" element={<DocumentsAndHistoryPage mode="documents" />} />
              <Route path="history" element={<DocumentsAndHistoryPage mode="history" />} />
              <Route path="settings" element={<SettingsPage />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Route>
          </Routes>
        </BrowserRouter>
      </AppProvider>
    </ErrorBoundary>
  )
}

export default App
