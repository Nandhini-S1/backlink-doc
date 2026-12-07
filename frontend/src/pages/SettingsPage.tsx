import React, { useEffect, useState } from 'react'
import {
  CheckCircle2,
  Cloud,
  CloudUpload,
  FolderCheck,
  HardDrive,
  KeyRound,
  RefreshCw,
  Save,
  ShieldCheck,
  Upload,
  Wifi,
} from 'lucide-react'
import { useApp } from '../context/appContextInstance'
import {
  checkStoragePath,
  extractErrorMessage,
  getFirebaseStatus,
  getSettings,
  syncAllToFirebase,
  testAiConnection,
  testFirebaseConnection,
  updateFirebaseConfig,
  updateSettings,
  uploadFirebaseCredentials,
} from '../services/api'
import type { FirebaseStatus, StorageCheckResult } from '../types'

export const SettingsPage: React.FC = () => {
  const { refreshSettings } = useApp()
  const [providerName, setProviderName] = useState('openai')
  const [baseUrl, setBaseUrl] = useState('')
  const [textModel, setTextModel] = useState('gpt-4o-mini')
  const [imageModel, setImageModel] = useState('dall-e-3')
  const [apiKeyInput, setApiKeyInput] = useState('')
  const [apiKeyMasked, setApiKeyMasked] = useState('')
  const [apiKeyConfigured, setApiKeyConfigured] = useState(false)

  const [storagePath, setStoragePath] = useState('D:\\Backlink_Content')
  const [storageStatus, setStorageStatus] = useState<StorageCheckResult | null>(null)

  const [wordMin, setWordMin] = useState(350)
  const [wordMax, setWordMax] = useState(400)
  const [faqCount, setFaqCount] = useState(5)
  const [imageCount, setImageCount] = useState(3)
  const [defaultLanguage, setDefaultLanguage] = useState('English')
  const [defaultFormats, setDefaultFormats] = useState<string[]>(['article', 'ppt', 'image', 'pdf'])

  const [saving, setSaving] = useState(false)
  const [testingAi, setTestingAi] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')

  // Firebase state
  const [fbStatus, setFbStatus] = useState<FirebaseStatus | null>(null)
  const [fbEnabled, setFbEnabled] = useState(false)
  const [fbSyncStorage, setFbSyncStorage] = useState(true)
  const [fbProjectId, setFbProjectId] = useState('')
  const [fbBucket, setFbBucket] = useState('')
  const [fbBusy, setFbBusy] = useState(false)

  useEffect(() => {
    const load = async () => {
      try {
        const [s, fb] = await Promise.all([getSettings(), getFirebaseStatus()])
        setProviderName(s.provider_name)
        setBaseUrl(s.base_url)
        setTextModel(s.text_model)
        setImageModel(s.image_model)
        setApiKeyMasked(s.api_key_masked)
        setApiKeyConfigured(s.api_key_configured)
        setStoragePath(s.default_storage_path)
        setWordMin(s.default_word_count_min)
        setWordMax(s.default_word_count_max)
        setFaqCount(s.default_faq_count)
        setImageCount(s.default_image_count)
        setDefaultLanguage(s.default_language)
        setDefaultFormats(s.default_output_formats)

        setFbStatus(fb)
        setFbEnabled(fb.firebase_enabled)
        setFbSyncStorage(fb.firebase_sync_storage)
        setFbProjectId(fb.firebase_project_id)
        setFbBucket(fb.firebase_storage_bucket)
      } catch (err) {
        setError(extractErrorMessage(err))
      }
    }
    load()
  }, [])

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    setError('')
    setNotice('')
    try {
      const updated = await updateSettings({
        provider_name: providerName,
        base_url: baseUrl,
        text_model: textModel,
        image_model: imageModel,
        api_key: apiKeyInput.trim() || undefined,
        default_storage_path: storagePath,
        default_word_count_min: wordMin,
        default_word_count_max: wordMax,
        default_faq_count: faqCount,
        default_image_count: imageCount,
        default_ppt_slides: 5,
        default_output_formats: defaultFormats,
        default_language: defaultLanguage,
      })
      setApiKeyInput('')
      setApiKeyMasked(updated.api_key_masked)
      setApiKeyConfigured(updated.api_key_configured)
      await refreshSettings()
      setNotice('Settings saved securely. API key is stored in local .env only.')
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setSaving(false)
    }
  }

  const handleTestAi = async () => {
    setTestingAi(true)
    setError('')
    setNotice('')
    try {
      const res = await testAiConnection()
      setNotice(`${res.message} (Text model: ${res.text_model || textModel})`)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setTestingAi(false)
    }
  }

  const handleCheckStorage = async () => {
    setError('')
    try {
      const res = await checkStoragePath(storagePath)
      setStorageStatus(res)
    } catch (err) {
      setError(extractErrorMessage(err))
    }
  }

  const toggleFormat = (fmt: string) => {
    setDefaultFormats((prev) => (prev.includes(fmt) ? prev.filter((x) => x !== fmt) : [...prev, fmt]))
  }

  const handleUploadFirebaseCreds = async (file: File | null) => {
    if (!file) return
    setFbBusy(true)
    setError('')
    setNotice('')
    try {
      const updated = await uploadFirebaseCredentials(file)
      setFbStatus(updated)
      setFbProjectId(updated.firebase_project_id)
      setFbBucket(updated.firebase_storage_bucket)
      setNotice(`Firebase credentials loaded (${updated.client_email}).`)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setFbBusy(false)
    }
  }

  const handleSaveFirebase = async () => {
    setFbBusy(true)
    setError('')
    setNotice('')
    try {
      const updated = await updateFirebaseConfig({
        firebase_enabled: fbEnabled,
        firebase_sync_storage: fbSyncStorage,
        firebase_project_id: fbProjectId,
        firebase_storage_bucket: fbBucket,
      })
      setFbStatus(updated)
      setNotice('Firebase configuration saved.')
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setFbBusy(false)
    }
  }

  const handleTestFirebase = async () => {
    setFbBusy(true)
    setError('')
    setNotice('')
    try {
      const res = await testFirebaseConnection()
      setNotice(res.message)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setFbBusy(false)
    }
  }

  const handleSyncAllFirebase = async () => {
    setFbBusy(true)
    setError('')
    setNotice('')
    try {
      const res = await syncAllToFirebase()
      setNotice(res.message)
    } catch (err) {
      setError(extractErrorMessage(err))
    } finally {
      setFbBusy(false)
    }
  }

  return (
    <form onSubmit={handleSave} className="space-y-6 max-w-4xl">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Settings</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Configure AI models, secure API credentials, D-drive storage, and generation defaults.
          </p>
        </div>
        <button type="submit" disabled={saving} className="btn-primary">
          <Save className="w-4 h-4" />
          <span>{saving ? 'Saving...' : 'Save All Settings'}</span>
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

      {/* AI Configuration */}
      <section className="card-surface p-6 space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <KeyRound className="w-5 h-5 text-blue-600" />
            <h2 className="font-semibold text-base">AI Provider Configuration</h2>
          </div>
          <button type="button" onClick={handleTestAi} disabled={testingAi} className="btn-secondary">
            <Wifi className="w-4 h-4" />
            <span>{testingAi ? 'Testing...' : 'Test API Connection'}</span>
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium mb-1">Provider</label>
            <select value={providerName} onChange={(e) => setProviderName(e.target.value)} className="input-field">
              <option value="openai">OpenAI (Official API)</option>
              <option value="openai_compatible">OpenAI-Compatible Endpoint</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">
              API Key ({apiKeyConfigured ? `Configured: ${apiKeyMasked}` : 'Not configured'})
            </label>
            <input
              type="password"
              value={apiKeyInput}
              onChange={(e) => setApiKeyInput(e.target.value)}
              placeholder={apiKeyConfigured ? 'Enter new key to replace existing...' : 'sk-...'}
              className="input-field"
            />
          </div>
          {providerName === 'openai_compatible' && (
            <div className="sm:col-span-2">
              <label className="block text-xs font-medium mb-1">Custom Base URL</label>
              <input
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
                placeholder="https://api.example.com/v1"
                className="input-field"
              />
            </div>
          )}
          <div>
            <label className="block text-xs font-medium mb-1">Text Generation Model</label>
            <input value={textModel} onChange={(e) => setTextModel(e.target.value)} className="input-field" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Image Generation Model</label>
            <input value={imageModel} onChange={(e) => setImageModel(e.target.value)} className="input-field" />
          </div>
        </div>
        <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
          <ShieldCheck className="w-4 h-4 text-emerald-600 shrink-0" />
          <span>API keys are saved in your local .env file and environment variables—never stored in SQLite or frontend code.</span>
        </div>
      </section>

      {/* Storage Configuration */}
      <section className="card-surface p-6 space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <HardDrive className="w-5 h-5 text-blue-600" />
            <h2 className="font-semibold text-base">Storage Location (D Drive Automation)</h2>
          </div>
          <button type="button" onClick={handleCheckStorage} className="btn-secondary">
            <FolderCheck className="w-4 h-4" />
            <span>Check Availability & Permissions</span>
          </button>
        </div>

        <div>
          <label className="block text-xs font-medium mb-1">Base Storage Folder</label>
          <input value={storagePath} onChange={(e) => setStoragePath(e.target.value)} className="input-field font-mono" />
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Default: D:\Backlink_Content\ — project-wise and date-wise folders are automatically created here.
          </p>
        </div>

        {storageStatus && (
          <div
            className={`p-3 rounded-lg border text-xs flex items-center gap-2 ${
              storageStatus.writable
                ? 'bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300'
                : 'bg-rose-50 dark:bg-rose-950/40 border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300'
            }`}
          >
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{storageStatus.message}</span>
          </div>
        )}
      </section>

      {/* General Settings */}
      <section className="card-surface p-6 space-y-4">
        <h2 className="font-semibold text-base">General Generation Defaults</h2>
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-medium mb-1">Min Article Body Words</label>
            <input
              type="number"
              value={wordMin}
              onChange={(e) => setWordMin(Number(e.target.value))}
              className="input-field"
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Max Article Body Words</label>
            <input
              type="number"
              value={wordMax}
              onChange={(e) => setWordMax(Number(e.target.value))}
              className="input-field"
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Default FAQs</label>
            <input
              type="number"
              value={faqCount}
              onChange={(e) => setFaqCount(Number(e.target.value))}
              className="input-field"
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Generated Images</label>
            <input
              type="number"
              min={1}
              max={5}
              value={imageCount}
              onChange={(e) => setImageCount(Number(e.target.value))}
              className="input-field"
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">PPT Slides (Fixed)</label>
            <input type="number" value={5} disabled className="input-field opacity-70" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Default Language</label>
            <input
              value={defaultLanguage}
              onChange={(e) => setDefaultLanguage(e.target.value)}
              className="input-field"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium mb-2">Default Output Formats</label>
          <div className="flex flex-wrap gap-3">
            {['article', 'ppt', 'image', 'pdf'].map((fmt) => (
              <label key={fmt} className="inline-flex items-center gap-2 text-sm cursor-pointer">
                <input
                  type="checkbox"
                  checked={defaultFormats.includes(fmt)}
                  onChange={() => toggleFormat(fmt)}
                  className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
                />
                <span className="uppercase text-xs font-semibold">{fmt}</span>
              </label>
            ))}
          </div>
        </div>
      </section>

      {/* Firebase Cloud Integration */}
      <section className="card-surface p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Cloud className="w-5 h-5 text-amber-500" />
            <div>
              <h2 className="font-semibold text-base">Firebase Cloud Sync (Firestore & Storage)</h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Optional cloud mirror alongside local SQLite and D:\Backlink_Content\.
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button type="button" onClick={handleTestFirebase} disabled={fbBusy} className="btn-secondary text-xs">
              <Wifi className="w-3.5 h-3.5" />
              <span>Test Firebase</span>
            </button>
            <button type="button" onClick={handleSyncAllFirebase} disabled={fbBusy} className="btn-secondary text-xs">
              <RefreshCw className={`w-3.5 h-3.5 ${fbBusy ? 'animate-spin' : ''}`} />
              <span>Sync All Now</span>
            </button>
            <button type="button" onClick={handleSaveFirebase} disabled={fbBusy} className="btn-primary text-xs">
              <CloudUpload className="w-3.5 h-3.5" />
              <span>Save Firebase Config</span>
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <label className="flex items-center gap-2.5 p-3 rounded-lg border border-slate-200 dark:border-slate-800 cursor-pointer">
            <input
              type="checkbox"
              checked={fbEnabled}
              onChange={(e) => setFbEnabled(e.target.checked)}
              className="rounded border-slate-300 text-blue-600"
            />
            <span className="text-sm font-medium">Enable Automatic Firestore Sync</span>
          </label>
          <label className="flex items-center gap-2.5 p-3 rounded-lg border border-slate-200 dark:border-slate-800 cursor-pointer">
            <input
              type="checkbox"
              checked={fbSyncStorage}
              onChange={(e) => setFbSyncStorage(e.target.checked)}
              className="rounded border-slate-300 text-blue-600"
            />
            <span className="text-sm font-medium">Backup Generated Files to Firebase Storage</span>
          </label>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium mb-1">Firebase Project ID</label>
            <input
              value={fbProjectId}
              onChange={(e) => setFbProjectId(e.target.value)}
              placeholder="my-firebase-project"
              className="input-field"
            />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Firebase Storage Bucket</label>
            <input
              value={fbBucket}
              onChange={(e) => setFbBucket(e.target.value)}
              placeholder="my-firebase-project.firebasestorage.app"
              className="input-field"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium mb-1">
            Service Account Key JSON ({fbStatus?.credentials_configured ? `Loaded: ${fbStatus.client_email}` : 'Not uploaded'})
          </label>
          <label className="flex items-center gap-3 px-4 py-3 rounded-lg border border-dashed border-slate-300 dark:border-slate-700 cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/50 transition text-sm">
            <Upload className="w-4 h-4 text-slate-500" />
            <span className="text-slate-600 dark:text-slate-300">
              {fbStatus?.credentials_configured
                ? 'Replace Firebase Service Account JSON (secrets/firebase-service-account.json)...'
                : 'Upload Firebase Service Account JSON (from Project Settings -> Service accounts)...'}
            </span>
            <input
              type="file"
              accept=".json,application/json"
              className="hidden"
              onChange={(e) => {
                handleUploadFirebaseCreds(e.target.files?.[0] ?? null)
                e.target.value = ''
              }}
            />
          </label>
        </div>
      </section>
    </form>
  )
}
