import React, { useCallback, useEffect, useState } from 'react'
import { getHealth, getSettings, listProjects } from '../services/api'
import type { AppSettings, Project } from '../types'
import { AppContext } from './appContextInstance'

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [projects, setProjects] = useState<Project[]>([])
  const [selectedProjectId, setSelectedProjectId] = useState<number | null>(null)
  const [settings, setSettings] = useState<AppSettings | null>(null)
  const [backendConnected, setBackendConnected] = useState<boolean>(false)
  const [theme, setTheme] = useState<'light' | 'dark'>(() => {
    const saved = localStorage.getItem('bcs_theme')
    return saved === 'dark' ? 'dark' : 'light'
  })

  useEffect(() => {
    const root = document.documentElement
    if (theme === 'dark') {
      root.classList.add('dark')
    } else {
      root.classList.remove('dark')
    }
    localStorage.setItem('bcs_theme', theme)
  }, [theme])

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === 'dark' ? 'light' : 'dark'))
  }, [])

  const refreshProjects = useCallback(async () => {
    const data = await listProjects()
    setProjects(data)
    setSelectedProjectId((curr) => {
      if (curr && data.some((p) => p.id === curr)) return curr
      return data.length > 0 ? data[0].id : null
    })
  }, [])

  const refreshSettings = useCallback(async () => {
    const s = await getSettings()
    setSettings(s)
  }, [])

  const retryConnection = useCallback(async () => {
    try {
      await getHealth()
      setBackendConnected(true)
      await Promise.all([refreshProjects(), refreshSettings()])
    } catch {
      setBackendConnected(false)
    }
  }, [refreshProjects, refreshSettings])

  useEffect(() => {
    retryConnection()
  }, [retryConnection])

  // Auto-retry every 3 seconds while backend is disconnected or projects have not loaded yet
  useEffect(() => {
    if (backendConnected && projects.length > 0) return
    const timer = window.setInterval(() => {
      retryConnection()
    }, 3000)
    return () => window.clearInterval(timer)
  }, [backendConnected, projects.length, retryConnection])

  const selectedProject = projects.find((p) => p.id === selectedProjectId) ?? null

  return (
    <AppContext.Provider
      value={{
        projects,
        selectedProjectId,
        setSelectedProjectId,
        selectedProject,
        refreshProjects,
        settings,
        refreshSettings,
        theme,
        toggleTheme,
        backendConnected,
        retryConnection,
      }}
    >
      {children}
    </AppContext.Provider>
  )
}
