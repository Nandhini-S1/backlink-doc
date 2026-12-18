/// <reference types="vite/client" />
import axios from 'axios'
import type {
  AppSettings,
  BlogSource,
  DashboardStats,
  FirebaseStatus,
  GenerationJob,
  Project,
  ProjectPptDesignsGroup,
  PromptTemplate,
  QualityCheckResult,
  StorageCheckResult,
  StructuredArticle,
} from '../types'

export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/+$/, '')
export const API_ORIGIN = API_BASE_URL.endsWith('/api') ? API_BASE_URL.slice(0, -4) : ''

export const resolveAssetUrl = (path?: string | null): string => {
  if (!path) return ''
  if (path.startsWith('http://') || path.startsWith('https://') || path.startsWith('data:')) return path
  return `${API_ORIGIN}${path.startsWith('/') ? '' : '/'}${path}`
}

export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 180000,
})

api.interceptors.response.use((response) => {
  if (typeof response.data === 'string' && response.data.trim().startsWith('<')) {
    return Promise.reject(new Error('Backend API is not connected (received HTML instead of JSON).'))
  }
  return response
})

export function extractErrorMessage(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const detail = err.response?.data?.detail
    if (typeof detail === 'string') return detail
    if (detail && typeof detail === 'object' && 'message' in detail) {
      return String((detail as { message: unknown }).message)
    }
    return err.message || 'Request failed.'
  }
  if (err instanceof Error) return err.message
  return 'Unexpected error occurred.'
}

// Dashboard & Health
export const getHealth = async () => (await api.get<{ status: string; app: string }>('/health')).data
export const getDashboardStats = async () => (await api.get<DashboardStats>('/dashboard/stats')).data

// Projects
export const listProjects = async () => (await api.get<Project[]>('/projects')).data
export const listProjectPptDesigns = async () => (await api.get<ProjectPptDesignsGroup[]>('/projects/ppt-designs')).data
export const createProject = async (payload: Record<string, string>) =>
  (await api.post<Project>('/projects', payload)).data
export const updateProject = async (id: number, payload: Record<string, string>) =>
  (await api.put<Project>(`/projects/${id}`, payload)).data
export const deleteProject = async (id: number) => (await api.delete(`/projects/${id}`)).data
export const uploadProjectLogo = async (id: number, file: File) => {
  const form = new FormData()
  form.append('file', file)
  return (await api.post<Project>(`/projects/${id}/logo`, form)).data
}

// Prompts
export const listPrompts = async (params?: { prompt_type?: string; project_id?: number }) =>
  (await api.get<PromptTemplate[]>('/prompts', { params })).data
export const createPrompt = async (payload: {
  name: string
  prompt_type: string
  content: string
  project_id: number | null
  is_active: boolean
}) => (await api.post<PromptTemplate>('/prompts', payload)).data
export const updatePrompt = async (
  id: number,
  payload: { name?: string; content?: string; project_id?: number | null; is_active?: boolean; change_note?: string }
) => (await api.put<PromptTemplate>(`/prompts/${id}`, payload)).data
export const restorePrompt = async (id: number) => (await api.post<PromptTemplate>(`/prompts/${id}/restore`)).data
export const deletePrompt = async (id: number) => (await api.delete(`/prompts/${id}`)).data
export const previewPrompt = async (payload: Record<string, unknown>) =>
  (await api.post<{ rendered_prompt: string }>('/prompts/preview', payload)).data

// Extraction & Generation
export const extractBlog = async (project_id: number, blog_url: string) =>
  (await api.post<BlogSource>('/extraction/extract', { project_id, blog_url })).data
export const createManualBlog = async (payload: Record<string, unknown>) =>
  (await api.post<BlogSource>('/extraction/manual', payload)).data

export const generateArticleDraft = async (payload: Record<string, unknown>) =>
  (await api.post<GenerationJob>('/generation/draft', payload)).data
export const runQualityCheck = async (
  article: StructuredArticle,
  primary_keyword: string,
  source_text: string
) =>
  (
    await api.post<QualityCheckResult>('/generation/quality-check', article, {
      params: { primary_keyword, source_text },
    })
  ).data
export const approveAndExport = async (
  jobId: number,
  payload: {
    article: StructuredArticle
    selected_formats?: string[]
    ppt_prompt_id?: number | null
    image_prompt_id?: number | null
    use_ai?: boolean
    video_source?: 'ppt' | 'youtube'
    youtube_url?: string
  }
) => (await api.post<GenerationJob>(`/generation/${jobId}/export`, payload)).data
export const retryGenerationFormats = async (
  jobId: number,
  formats: string[],
  use_ai = true,
  video_source: 'ppt' | 'youtube' = 'ppt',
  youtube_url = ''
) => (await api.post<GenerationJob>(`/generation/${jobId}/retry`, { formats, use_ai, video_source, youtube_url })).data

export const listGenerationJobs = async (params?: {
  project_id?: number
  date_str?: string
  doc_type?: string
  status?: string
  search?: string
}) => (await api.get<GenerationJob[]>('/generation/jobs', { params })).data
export const getGenerationJob = async (jobId: number) =>
  (await api.get<GenerationJob>(`/generation/jobs/${jobId}`)).data
export const deleteGenerationJob = async (jobId: number, delete_files = false) =>
  (await api.delete(`/generation/jobs/${jobId}`, { params: { delete_files } })).data

// Settings & Storage
export const getSettings = async () => (await api.get<AppSettings>('/settings')).data
export const updateSettings = async (payload: Record<string, unknown>) =>
  (await api.put<AppSettings>('/settings', payload)).data
export const testAiConnection = async () =>
  (await api.post<{ connected: boolean; message: string; text_model?: string }>('/settings/test-ai')).data
export const checkStoragePath = async (path: string) =>
  (await api.post<StorageCheckResult>('/storage/check', { path })).data
export const openFolder = async (path: string) =>
  (await api.post<{ message: string }>('/storage/open-folder', { path })).data
export const openFile = async (path: string) =>
  (await api.post<{ message: string }>('/storage/open-file', { path })).data

export const getDocumentDownloadUrl = (docId: number) => `${API_BASE_URL}/generation/documents/${docId}/download`
export const getDocumentPreviewUrl = (docId: number) => `${API_BASE_URL}/generation/documents/${docId}/download?inline=true`
export const getImageDownloadUrl = (imageId: number) => `${API_BASE_URL}/generation/images/${imageId}/download`
export const getJobDownloadAllUrl = (jobId: number) => `${API_BASE_URL}/generation/jobs/${jobId}/download-all`

export const downloadFileFromUrl = async (url: string, fallbackFilename: string): Promise<void> => {
  const resp = await axios.get<Blob>(url, { responseType: 'blob', timeout: 180000 })
  const disposition = String(resp.headers['content-disposition'] || '')
  const match = disposition.match(/filename="?([^"]+)"?/i)
  const filename = match?.[1] || fallbackFilename
  const blobUrl = URL.createObjectURL(resp.data)
  const link = document.createElement('a')
  link.href = blobUrl
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(blobUrl), 5000)
}

// Firebase
export const getFirebaseStatus = async () => (await api.get<FirebaseStatus>('/firebase/status')).data
export const updateFirebaseConfig = async (payload: {
  firebase_enabled?: boolean
  firebase_sync_storage?: boolean
  firebase_project_id?: string
  firebase_storage_bucket?: string
}) => (await api.put<FirebaseStatus>('/firebase/config', payload)).data
export const uploadFirebaseCredentials = async (file: File) => {
  const form = new FormData()
  form.append('file', file)
  return (await api.post<FirebaseStatus>('/firebase/upload-credentials', form)).data
}
export const testFirebaseConnection = async () =>
  (await api.post<{ connected: boolean; message: string; project_id?: string }>('/firebase/test')).data
export const syncAllToFirebase = async () =>
  (
    await api.post<{
      projects_synced: number
      prompts_synced: number
      jobs_synced: number
      files_uploaded: number
      message: string
    }>('/firebase/sync-all')
  ).data
