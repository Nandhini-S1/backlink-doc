import { createContext, useContext } from 'react'
import type { AppSettings, Project } from '../types'

export interface AppContextValue {
  projects: Project[]
  selectedProjectId: number | null
  setSelectedProjectId: (id: number | null) => void
  selectedProject: Project | null
  refreshProjects: () => Promise<void>
  settings: AppSettings | null
  refreshSettings: () => Promise<void>
  theme: 'light' | 'dark'
  toggleTheme: () => void
  backendConnected: boolean
  retryConnection: () => Promise<void>
}

export const AppContext = createContext<AppContextValue | undefined>(undefined)

export const useApp = (): AppContextValue => {
  const ctx = useContext(AppContext)
  if (!ctx) throw new Error('useApp must be used within AppProvider')
  return ctx
}
