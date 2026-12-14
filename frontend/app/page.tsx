'use client'

import { useCallback, useEffect, useState } from 'react'
import {
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  Download,
  FileText,
  Lock,
  Pause,
  Play,
  Plus,
  RefreshCw,
  Save,
  Shield,
  Sliders,
  Trash2,
  Unlock,
} from 'lucide-react'

const API_BASE = '/api/backend/v1'

interface ControllerConfig {
  default_model: string
  ollama_url: string
  max_concurrent: number
  max_rpm: number
  max_steps_per_session: number
  max_session_tokens: number
  request_timeout_s: number
  strip_think_tags: boolean
  allow_custom_qwen_tag: boolean
  allow_remote_host: boolean
  paused: boolean
  enforce_stage_gates: boolean
  target_beats: number
  min_words: number
  target_words: number
  max_words: number
  prose_anchor_words: number
  max_beat_retries: number
  ban_em_dashes: boolean
  ban_discipline_signposting: boolean
  ban_filler_openers: boolean
  ban_narrative_bullets: boolean
  ban_nonfinal_wrapup: boolean
}

interface ControllerStatus {
  provider: string
  default_model: string
  allowed_models: string[]
  ollama_url: string
  paused: boolean
  active_calls: number
  stage_order: string[]
  stage_prerequisites: Record<string, string[]>
  config: ControllerConfig
  limits: {
    max_concurrent: number
    max_rpm: number
    rpm_used_last_60s: number
    max_steps_per_session: number
    max_session_tokens: number
    request_timeout_s: number
    strip_think_tags: boolean
  }
  recent_audit: Array<{
    ts?: string
    stage?: string
    model?: string
    status?: string
    reason?: string
  }>
}

interface LedgerEntry {
  id: string
  category: string
  entry_key: string
  entry_value: string
  depends_on: string
  introduced_at_beat: number
  locked: boolean
}

interface StyleViolation {
  code: string
  message: string
  sample?: string
}

interface BeatRow {
  beat_index: number
  chapter_number: number
  title: string
  objective: string
  is_narrative: boolean
  is_final: boolean
  status: string
  prose: string
  word_count: number
  attempts: number
  lint_report?: {
    passed?: boolean
    word_count?: number
    violations?: StyleViolation[]
  }
}

interface BookProject {
  id: string
  title: string
  brief: string
  style_guide: string
  genre: string
  target_beats: number
  min_words: number
  target_words: number
  prose_anchor_words: number
  passed_gates: string[]
  beats_total?: number
  beats_committed?: number
  total_words?: number
}

interface BookDetailPayload {
  project: BookProject
  beats: BeatRow[]
  ledger: LedgerEntry[]
  ledger_categories: string[]
  prose_anchor_preview: string
  prose_anchor_word_count: number
}

const STAGES = ['concept', 'outline', 'beat_plan', 'beat_draft'] as const
const LEDGER_CATEGORIES = [
  'definition',
  'timeline',
  'argument_dependency',
  'terminology',
  'character',
] as const

export default function QwenBookStudioPage() {
  const [status, setStatus] = useState<ControllerStatus | null>(null)
  const [config, setConfig] = useState<ControllerConfig | null>(null)
  const [installedModels, setInstalledModels] = useState<string[]>([])
  const [allowedModels, setAllowedModels] = useState<string[]>([])
  const [ollamaOnline, setOllamaOnline] = useState<boolean>(false)
  const [projects, setProjects] = useState<BookProject[]>([])
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [detail, setDetail] = useState<BookDetailPayload | null>(null)
  const [selectedBeatIdx, setSelectedBeatIdx] = useState<number>(1)
  const [activeTab, setActiveTab] = useState<'studio' | 'ledger' | 'config' | 'lint'>('studio')

  // New book form
  const [newTitle, setNewTitle] = useState('')
  const [newGenre, setNewGenre] = useState('Non-Fiction / Literary')
  const [newBrief, setNewBrief] = useState('')
  const [newStyleGuide, setNewStyleGuide] = useState(
    'Direct, grounded prose. Zero em dashes. Zero bullet lists in narrative. No summary wrap-ups on non-final beats.'
  )
  const [newTargetBeats, setNewTargetBeats] = useState<number>(180)

  // Ledger form
  const [ledgerCat, setLedgerCat] = useState<string>('definition')
  const [ledgerKey, setLedgerKey] = useState('')
  const [ledgerVal, setLedgerVal] = useState('')
  const [ledgerDep, setLedgerDep] = useState('')

  // 500-Word Topic Smoke Test state
  const [qtTopic, setQtTopic] = useState('')
  const [qtMinWords, setQtMinWords] = useState<number>(500)
  const [qtTopics, setQtTopics] = useState<string[]>([
    'How winter icebreakers keep Great Lakes shipping lanes open through February',
    'How nineteenth-century Fresnel lenses kept lighthouse beams visible through coastal fog',
    'The craft of building dry-stone farm walls that stand for a century without mortar',
    'How small-town grain elevators shaped branch railroads across the upper Midwest',
    'Why split white-cedar roof shingles outlast pine in wet northern lakeshore climates',
    'How logging river drives moved white pine down Michigan rivers during the spring thaw',
  ])
  const [qtResult, setQtResult] = useState<{
    passed: boolean
    topic: string
    model: string
    word_count: number
    attempts: number
    prose: string
    error?: string
  } | null>(null)

  // Style gate live test
  const [lintSample, setLintSample] = useState('')
  const [lintIsFinal, setLintIsFinal] = useState(false)
  const [lintResult, setLintResult] = useState<{
    passed: boolean
    word_count: number
    violations: StyleViolation[]
  } | null>(null)

  const [busy, setBusy] = useState<string | null>(null)
  const [banner, setBanner] = useState<{ type: 'ok' | 'err'; text: string } | null>(null)

  const showBanner = (type: 'ok' | 'err', text: string) => setBanner({ type, text })

  const fetchController = useCallback(async () => {
    try {
      const [statusRes, modelsRes] = await Promise.all([
        fetch(`${API_BASE}/controller/status`),
        fetch(`${API_BASE}/controller/models`),
      ])
      if (statusRes.ok) {
        const sData: ControllerStatus = await statusRes.json()
        setStatus(sData)
        setConfig(sData.config)
        setNewTargetBeats(sData.config.target_beats || 180)
      }
      if (modelsRes.ok) {
        const mData = await modelsRes.json()
        setInstalledModels(Array.isArray(mData.installed_qwen_models) ? mData.installed_qwen_models : [])
        setAllowedModels(Array.isArray(mData.allowed_models) ? mData.allowed_models : [])
        setOllamaOnline(Boolean(mData.ollama_reachable))
      }
    } catch (err) {
      showBanner('err', `Backend unreachable: ${err instanceof Error ? err.message : 'network error'}`)
    }
  }, [])

  const fetchProjects = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/books`)
      if (res.ok) {
        const data = await res.json()
        const list: BookProject[] = data.projects || []
        setProjects(list)
        if (!selectedId && list.length > 0) {
          setSelectedId(list[0].id)
        }
      }
    } catch {
      // handled by status banner
    }
  }, [selectedId])

  const fetchProjectDetail = useCallback(async (id: string) => {
    try {
      const res = await fetch(`${API_BASE}/books/${id}`)
      if (res.ok) {
        const data: BookDetailPayload = await res.json()
        setDetail(data)
      }
    } catch {
      // ignore
    }
  }, [])

  useEffect(() => {
    fetchController()
    fetchProjects()
  }, [fetchController, fetchProjects])

  useEffect(() => {
    if (selectedId) {
      fetchProjectDetail(selectedId)
    }
  }, [selectedId, fetchProjectDetail])

  const toggleKillSwitch = async () => {
    if (!status) return
    setBusy('kill')
    try {
      const endpoint = status.paused ? 'resume' : 'pause'
      const res = await fetch(`${API_BASE}/controller/${endpoint}`, { method: 'POST' })
      if (!res.ok) throw new Error('Failed to toggle kill switch')
      await fetchController()
      showBanner(
        'ok',
        status.paused ? 'Qwen controller RESUMED.' : 'Qwen controller PAUSED (kill switch armed).'
      )
    } catch (err) {
      showBanner('err', err instanceof Error ? err.message : 'Error toggling kill switch')
    } finally {
      setBusy(null)
    }
  }

  const saveConfig = async () => {
    if (!config) return
    setBusy('save-config')
    try {
      const res = await fetch(`${API_BASE}/controller/config`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(config),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Failed to save configuration')
      await fetchController()
      showBanner('ok', 'Qwen Controller, Beat Chunking, and Anti-LLM Style Gate settings saved to SQLite.')
    } catch (err) {
      showBanner('err', err instanceof Error ? err.message : 'Config save failed')
    } finally {
      setBusy(null)
    }
  }

  const createBook = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!newTitle.trim() || newBrief.trim().length < 10) {
      showBanner('err', 'Provide a title and a brief of at least 10 characters.')
      return
    }
    setBusy('create-book')
    try {
      const res = await fetch(`${API_BASE}/books`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          title: newTitle.trim(),
          brief: newBrief.trim(),
          genre: newGenre.trim(),
          style_guide: newStyleGuide.trim(),
          target_beats: newTargetBeats,
        }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Could not create book')
      setNewTitle('')
      setNewBrief('')
      await fetchProjects()
      setSelectedId(data.project.id)
      showBanner('ok', `Created "${data.project.title}" (${data.project.target_beats} beats configured).`)
    } catch (err) {
      showBanner('err', err instanceof Error ? err.message : 'Create book failed')
    } finally {
      setBusy(null)
    }
  }

  const runStage = async (stage: 'concept' | 'outline' | 'beat-plan') => {
    if (!detail) return
    setBusy(`stage-${stage}`)
    try {
      const res = await fetch(`${API_BASE}/books/${detail.project.id}/stage/${stage}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(stage === 'beat-plan' ? { target_beats: detail.project.target_beats } : {}),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || `Stage ${stage} blocked`)
      await Promise.all([fetchProjectDetail(detail.project.id), fetchProjects(), fetchController()])
      showBanner('ok', `Stage gate "${stage}" PASSED via local Qwen.`)
    } catch (err) {
      showBanner('err', err instanceof Error ? err.message : `Stage ${stage} failed`)
    } finally {
      setBusy(null)
    }
  }

  const draftBeat = async (beatIndex?: number) => {
    if (!detail) return
    setBusy(beatIndex ? `draft-${beatIndex}` : 'draft-next')
    try {
      const url = beatIndex
        ? `${API_BASE}/books/${detail.project.id}/beats/${beatIndex}/draft`
        : `${API_BASE}/books/${detail.project.id}/beats/draft-next`
      const res = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(beatIndex ? {} : { count: 1 }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || 'Beat draft blocked by controller')
      await Promise.all([fetchProjectDetail(detail.project.id), fetchProjects(), fetchController()])
      const beatRes = beatIndex ? data : (data.drafted && data.drafted[0]) || data
      if (beatRes?.committed) {
        if (beatRes.beat_index) setSelectedBeatIdx(beatRes.beat_index)
        showBanner(
          'ok',
          `Beat #${beatRes.beat_index} PASSED Anti-LLM Style Gate (${beatRes.word_count} words in ${beatRes.attempts} attempt(s)) and committed.`
        )
      } else if (beatRes?.beat_index) {
        setSelectedBeatIdx(beatRes.beat_index)
        showBanner(
          'err',
          `Beat #${beatRes.beat_index} REJECTED after ${beatRes.attempts} attempt(s) by Style Gate (not committed).`
        )
      } else {
        showBanner('ok', 'All planned beats are already committed.')
      }
    } catch (err) {
      showBanner('err', err instanceof Error ? err.message : 'Beat draft failed')
    } finally {
      setBusy(null)
    }
  }

  const addLedgerEntry = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!detail || !ledgerKey.trim() || !ledgerVal.trim()) return
    setBusy('add-ledger')
    try {
      const res = await fetch(`${API_BASE}/books/${detail.project.id}/ledger`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          category: ledgerCat,
          entry_key: ledgerKey.trim(),
          entry_value: ledgerVal.trim(),
          depends_on: ledgerDep.trim(),
          locked: true,
        }),
      })
      if (!res.ok) throw new Error('Failed to lock ledger entry')
      setLedgerKey('')
      setLedgerVal('')
      setLedgerDep('')
      await fetchProjectDetail(detail.project.id)
      showBanner('ok', 'Locked Rolling State Ledger entry saved to SQLite.')
    } catch (err) {
      showBanner('err', err instanceof Error ? err.message : 'Ledger save failed')
    } finally {
      setBusy(null)
    }
  }

  const deleteLedgerEntry = async (entryId: string) => {
    if (!detail) return
    try {
      await fetch(`${API_BASE}/books/${detail.project.id}/ledger/${entryId}`, { method: 'DELETE' })
      await fetchProjectDetail(detail.project.id)
    } catch {
      // ignore
    }
  }

  const pickRandomSmokeTopic = () => {
    const choice = qtTopics[Math.floor(Math.random() * qtTopics.length)]
    setQtTopic(choice)
  }

  const runQuickSmokeTest = async () => {
    setBusy('quick-test')
    try {
      const res = await fetch(`${API_BASE}/controller/quick-test`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          topic: qtTopic.trim() || null,
          min_words: qtMinWords,
        }),
      })
      const data = await res.json()
      if (!res.ok) throw new Error(data.detail || data.message || 'Quick test blocked')
      if (data.topic) setQtTopic(data.topic)
      setQtResult(data)
      await fetchController()
      if (data.passed) {
        showBanner('ok', `500-Word Smoke Test PASSED (${data.word_count} words in ${data.attempts} attempt(s) via ${data.model}).`)
      } else {
        showBanner('err', data.error || 'Smoke test failed Anti-LLM Style Gate.')
      }
    } catch (err) {
      showBanner('err', err instanceof Error ? err.message : 'Quick smoke test failed')
    } finally {
      setBusy(null)
    }
  }

  const runStyleLintTest = async () => {
    if (!detail || !lintSample.trim()) return
    setBusy('lint-test')
    try {
      const res = await fetch(`${API_BASE}/books/${detail.project.id}/style-lint`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          text: lintSample,
          is_final_beat: lintIsFinal,
          is_narrative: true,
        }),
      })
      const data = await res.json()
      if (res.ok && data.lint) setLintResult(data.lint)
    } finally {
      setBusy(null)
    }
  }

  const project = detail?.project || null
  const beats = detail?.beats || []
  const ledger = detail?.ledger || []
  const activeBeat = beats.find((b) => b.beat_index === selectedBeatIdx) || beats[0] || null
  const passedSet = new Set(project?.passed_gates || [])
  const modelOptions = allowedModels.length > 0 ? allowedModels : installedModels

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      {/* Top Controller Bar */}
      <header className="border-b border-slate-800 bg-slate-900/90 sticky top-0 z-20 backdrop-blur">
        <div className="max-w-7xl mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="h-9 w-9 rounded-lg bg-teal-500/15 border border-teal-500/30 flex items-center justify-center">
              <BookOpen className="h-5 w-5 text-teal-400" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-white leading-tight">
                Qwen Book Studio
              </h1>
              <p className="text-xs text-slate-400">
                100% Local Qwen (Ollama) · Sequential Stage Gates · 150–250 Beats · SQLite Ledger · Anti-LLM Style Gate
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            <span
              className={`text-xs px-2.5 py-1 rounded-md border font-mono ${
                ollamaOnline
                  ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-300'
                  : 'bg-amber-500/10 border-amber-500/30 text-amber-300'
              }`}
            >
              {ollamaOnline
                ? `Ollama Ready · ${status?.default_model || 'qwen3:8b'}`
                : `Ollama Offline (${status?.ollama_url || '127.0.0.1:11434'})`}
            </span>

            <button
              onClick={fetchController}
              className="text-xs px-2.5 py-1.5 rounded-md bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 flex items-center gap-1.5"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Scan Ollama
            </button>

            <button
              onClick={toggleKillSwitch}
              disabled={busy === 'kill'}
              className={`text-xs px-3 py-1.5 rounded-md font-semibold flex items-center gap-1.5 ${
                status?.paused
                  ? 'bg-emerald-500 hover:bg-emerald-400 text-slate-950'
                  : 'bg-rose-600 hover:bg-rose-500 text-white'
              }`}
            >
              {status?.paused ? (
                <>
                  <Play className="h-3.5 w-3.5" /> Resume Qwen
                </>
              ) : (
                <>
                  <Pause className="h-3.5 w-3.5" /> Kill Switch (Pause)
                </>
              )}
            </button>
          </div>
        </div>

        {/* Navigation Tabs */}
        <div className="max-w-7xl mx-auto px-4 flex gap-1 border-t border-slate-800/70 overflow-x-auto">
          {[
            { id: 'studio', label: 'Stage Gates & Beats', icon: FileText },
            { id: 'ledger', label: 'Rolling State Ledger & Prose Anchor', icon: Lock },
            { id: 'config', label: 'Qwen Controller & Style Gate Config', icon: Sliders },
            { id: 'lint', label: '500-Word Test & Style Gate', icon: Shield },
          ].map((t) => {
            const Icon = t.icon
            const active = activeTab === t.id
            return (
              <button
                key={t.id}
                onClick={() => setActiveTab(t.id as typeof activeTab)}
                className={`px-3.5 py-2.5 text-xs font-medium flex items-center gap-1.5 border-b-2 whitespace-nowrap transition-colors ${
                  active
                    ? 'border-teal-400 text-teal-300'
                    : 'border-transparent text-slate-400 hover:text-slate-200'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {t.label}
              </button>
            )
          })}
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 py-6 space-y-6">
        {banner && (
          <div
            className={`px-4 py-3 rounded-lg border text-sm flex items-center justify-between ${
              banner.type === 'ok'
                ? 'bg-emerald-950/60 border-emerald-700/60 text-emerald-200'
                : 'bg-rose-950/60 border-rose-700/60 text-rose-200'
            }`}
          >
            <div className="flex items-center gap-2">
              {banner.type === 'ok' ? (
                <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0" />
              ) : (
                <AlertTriangle className="h-4 w-4 text-rose-400 shrink-0" />
              )}
              <span>{banner.text}</span>
            </div>
            <button
              onClick={() => setBanner(null)}
              className="text-xs opacity-70 hover:opacity-100 ml-4"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* TAB: CONFIG */}
        {activeTab === 'config' && config && (
          <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-white">
                  Local Qwen Controller Settings (Persisted in SQLite)
                </h2>
                <span className="text-xs text-teal-400 font-mono">Zero CLI Required</span>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <label className="block text-xs text-slate-300">
                  Local Qwen Model
                  <input
                    list="ollama-qwen-models"
                    value={config.default_model}
                    onChange={(e) => setConfig({ ...config, default_model: e.target.value })}
                    className="mt-1 w-full bg-slate-950 border border-slate-700 rounded-md px-2.5 py-2 text-xs text-white font-mono"
                    placeholder="qwen3:8b"
                  />
                  <datalist id="ollama-qwen-models">
                    {modelOptions.map((m) => (
                      <option key={m} value={m} />
                    ))}
                  </datalist>
                </label>

                <label className="block text-xs text-slate-300">
                  Ollama Local Endpoint
                  <input
                    value={config.ollama_url}
                    onChange={(e) => setConfig({ ...config, ollama_url: e.target.value })}
                    className="mt-1 w-full bg-slate-950 border border-slate-700 rounded-md px-2.5 py-2 text-xs text-white font-mono"
                  />
                </label>

                <label className="block text-xs text-slate-300">
                  Default Beat Count (150–250)
                  <input
                    type="number"
                    min={150}
                    max={250}
                    value={config.target_beats}
                    onChange={(e) => setConfig({ ...config, target_beats: Number(e.target.value) })}
                    className="mt-1 w-full bg-slate-950 border border-slate-700 rounded-md px-2.5 py-2 text-xs text-white font-mono"
                  />
                </label>

                <label className="block text-xs text-slate-300">
                  Verbatim Prose Anchor (Words)
                  <input
                    type="number"
                    min={500}
                    max={3000}
                    step={100}
                    value={config.prose_anchor_words}
                    onChange={(e) =>
                      setConfig({ ...config, prose_anchor_words: Number(e.target.value) })
                    }
                    className="mt-1 w-full bg-slate-950 border border-slate-700 rounded-md px-2.5 py-2 text-xs text-white font-mono"
                  />
                </label>

                <label className="block text-xs text-slate-300">
                  Max Auto-Regen Retries / Beat
                  <input
                    type="number"
                    min={1}
                    max={8}
                    value={config.max_beat_retries}
                    onChange={(e) =>
                      setConfig({ ...config, max_beat_retries: Number(e.target.value) })
                    }
                    className="mt-1 w-full bg-slate-950 border border-slate-700 rounded-md px-2.5 py-2 text-xs text-white font-mono"
                  />
                </label>

                <label className="block text-xs text-slate-300">
                  Max Concurrent / Max RPM
                  <div className="mt-1 grid grid-cols-2 gap-2">
                    <input
                      type="number"
                      min={1}
                      max={8}
                      value={config.max_concurrent}
                      onChange={(e) =>
                        setConfig({ ...config, max_concurrent: Number(e.target.value) })
                      }
                      className="bg-slate-950 border border-slate-700 rounded-md px-2 py-2 text-xs text-white font-mono"
                    />
                    <input
                      type="number"
                      min={1}
                      max={120}
                      value={config.max_rpm}
                      onChange={(e) => setConfig({ ...config, max_rpm: Number(e.target.value) })}
                      className="bg-slate-950 border border-slate-700 rounded-md px-2 py-2 text-xs text-white font-mono"
                    />
                  </div>
                </label>
              </div>

              <label className="flex items-center gap-2.5 text-xs text-slate-200 pt-2">
                <input
                  type="checkbox"
                  checked={config.enforce_stage_gates}
                  onChange={(e) =>
                    setConfig({ ...config, enforce_stage_gates: e.target.checked })
                  }
                  className="rounded border-slate-600 bg-slate-950 text-teal-500"
                />
                Enforce Sequential Stage Gates (CONCEPT → OUTLINE → BEAT_PLAN → BEAT_DRAFT)
              </label>

              {installedModels.length > 0 && (
                <div className="pt-2 border-t border-slate-800">
                  <p className="text-xs text-slate-400 mb-1.5">Installed Local Ollama Qwen Models:</p>
                  <div className="flex flex-wrap gap-1.5">
                    {installedModels.map((m) => (
                      <button
                        key={m}
                        type="button"
                        onClick={() => setConfig({ ...config, default_model: m })}
                        className={`text-xs font-mono px-2 py-1 rounded border ${
                          config.default_model === m
                            ? 'bg-teal-500/20 border-teal-400 text-teal-200'
                            : 'bg-slate-950 border-slate-700 text-slate-300 hover:border-slate-500'
                        }`}
                      >
                        {m}
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>

            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
              <h2 className="text-sm font-semibold text-white">
                Deterministic Anti-LLM Style Gate Rules
              </h2>

              <div className="grid grid-cols-2 gap-3">
                <label className="block text-xs text-slate-300">
                  Word Floor / Beat (700–1000)
                  <input
                    type="number"
                    min={700}
                    max={1000}
                    step={25}
                    value={config.min_words}
                    onChange={(e) => setConfig({ ...config, min_words: Number(e.target.value) })}
                    className="mt-1 w-full bg-slate-950 border border-slate-700 rounded-md px-2.5 py-2 text-xs text-white font-mono"
                  />
                </label>

                <label className="block text-xs text-slate-300">
                  Target Words / Beat (700–1000)
                  <input
                    type="number"
                    min={700}
                    max={1000}
                    step={25}
                    value={config.target_words}
                    onChange={(e) => setConfig({ ...config, target_words: Number(e.target.value) })}
                    className="mt-1 w-full bg-slate-950 border border-slate-700 rounded-md px-2.5 py-2 text-xs text-white font-mono"
                  />
                </label>
              </div>

              <div className="space-y-2.5 text-xs text-slate-200">
                {[
                  ['ban_em_dashes', 'Reject em dashes (—, --, spaced en-dashes)'],
                  ['ban_discipline_signposting', 'Reject discipline signposting ("From a sociological perspective...")'],
                  ['ban_filler_openers', 'Reject banned AI filler openers ("In today\'s world", "Delve into")'],
                  ['ban_narrative_bullets', 'Reject bullet/numbered list crutches inside narrative beats'],
                  ['ban_nonfinal_wrapup', 'Enforce strict NO WRAP-UP / recap endings on non-final beats'],
                  ['strip_think_tags', 'Strip <think> tags and reject assistant meta-chatter'],
                ].map(([key, label]) => (
                  <label key={key} className="flex items-center gap-2.5">
                    <input
                      type="checkbox"
                      checked={Boolean(config[key as keyof ControllerConfig])}
                      onChange={(e) => setConfig({ ...config, [key]: e.target.checked })}
                      className="rounded border-slate-600 bg-slate-950 text-teal-500"
                    />
                    {label}
                  </label>
                ))}
              </div>

              <button
                onClick={saveConfig}
                disabled={busy === 'save-config'}
                className="w-full bg-teal-500 hover:bg-teal-400 text-slate-950 font-semibold text-xs py-2.5 px-4 rounded-lg flex items-center justify-center gap-2"
              >
                <Save className="h-4 w-4" />
                {busy === 'save-config' ? 'Saving...' : 'Save Configuration to SQLite'}
              </button>
            </div>
          </section>
        )}

        {/* TAB: STUDIO */}
        {activeTab === 'studio' && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <aside className="lg:col-span-4 space-y-4">
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-3">
                <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  Book Projects ({projects.length})
                </h2>
                <div className="space-y-2 max-h-64 overflow-y-auto">
                  {projects.length === 0 && (
                    <p className="text-xs text-slate-500">
                      No books yet. Create one below to start the stage-gated Qwen pipeline.
                    </p>
                  )}
                  {projects.map((p) => (
                    <button
                      key={p.id}
                      onClick={() => setSelectedId(p.id)}
                      className={`w-full text-left p-3 rounded-lg border transition-colors ${
                        selectedId === p.id
                          ? 'bg-teal-500/10 border-teal-500/50 text-white'
                          : 'bg-slate-950 border-slate-800 text-slate-300 hover:border-slate-700'
                      }`}
                    >
                      <div className="text-sm font-medium truncate">{p.title}</div>
                      <div className="text-[11px] text-slate-400 mt-1 flex justify-between font-mono">
                        <span>
                          {p.beats_committed || 0}/{p.beats_total || p.target_beats} beats
                        </span>
                        <span>{(p.total_words || 0).toLocaleString()} w</span>
                      </div>
                    </button>
                  ))}
                </div>
              </div>

              <form
                onSubmit={createBook}
                className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-3"
              >
                <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  New Book Project
                </h2>
                <input
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  placeholder="Book Title"
                  required
                  className="w-full bg-slate-950 border border-slate-700 rounded-md px-3 py-2 text-xs text-white"
                />
                <div className="grid grid-cols-2 gap-2">
                  <input
                    value={newGenre}
                    onChange={(e) => setNewGenre(e.target.value)}
                    placeholder="Genre"
                    className="bg-slate-950 border border-slate-700 rounded-md px-3 py-2 text-xs text-white"
                  />
                  <input
                    type="number"
                    min={150}
                    max={250}
                    value={newTargetBeats}
                    onChange={(e) => setNewTargetBeats(Number(e.target.value))}
                    title="Target Beats (150-250)"
                    className="bg-slate-950 border border-slate-700 rounded-md px-3 py-2 text-xs text-white font-mono"
                  />
                </div>
                <textarea
                  value={newBrief}
                  onChange={(e) => setNewBrief(e.target.value)}
                  placeholder="Book premise, argument arc, or plot brief (min 10 chars)..."
                  rows={3}
                  required
                  className="w-full bg-slate-950 border border-slate-700 rounded-md px-3 py-2 text-xs text-white"
                />
                <textarea
                  value={newStyleGuide}
                  onChange={(e) => setNewStyleGuide(e.target.value)}
                  placeholder="Voice & Style Constraints"
                  rows={2}
                  className="w-full bg-slate-950 border border-slate-700 rounded-md px-3 py-2 text-xs text-white"
                />
                <button
                  type="submit"
                  disabled={busy === 'create-book'}
                  className="w-full bg-teal-500 hover:bg-teal-400 text-slate-950 font-semibold text-xs py-2 rounded-lg flex items-center justify-center gap-1.5"
                >
                  <Plus className="h-3.5 w-3.5" />
                  {busy === 'create-book' ? 'Creating...' : 'Create Book'}
                </button>
              </form>
            </aside>

            <div className="lg:col-span-8 space-y-4">
              {!project ? (
                <div className="bg-slate-900 border border-slate-800 rounded-xl p-10 text-center text-sm text-slate-400">
                  Select or create a book project on the left to unlock the sequential Qwen stage gates.
                </div>
              ) : (
                <>
                  <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <h2 className="text-lg font-semibold text-white">{project.title}</h2>
                        <p className="text-xs text-slate-400">
                          {project.target_beats} beats · ≥{project.min_words} words/beat floor ·{' '}
                          {project.prose_anchor_words}-word verbatim anchor
                        </p>
                      </div>
                      <a
                        href={`${API_BASE}/books/${project.id}/export`}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs px-3 py-1.5 rounded-md bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200 flex items-center gap-1.5"
                      >
                        <Download className="h-3.5 w-3.5" /> Export Markdown
                      </a>
                    </div>

                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                      {STAGES.map((st, idx) => {
                        const passed = passedSet.has(st)
                        const prevPassed = idx === 0 || passedSet.has(STAGES[idx - 1])
                        return (
                          <div
                            key={st}
                            className={`p-3 rounded-lg border ${
                              passed
                                ? 'bg-emerald-950/40 border-emerald-700/60'
                                : prevPassed
                                  ? 'bg-slate-950 border-teal-500/40'
                                  : 'bg-slate-950/60 border-slate-800 opacity-60'
                            }`}
                          >
                            <div className="flex items-center justify-between mb-2">
                              <span className="text-[11px] font-mono uppercase text-slate-300">
                                {idx + 1}. {st}
                              </span>
                              {passed ? (
                                <Unlock className="h-3.5 w-3.5 text-emerald-400" />
                              ) : (
                                <Lock className="h-3.5 w-3.5 text-slate-500" />
                              )}
                            </div>
                            {st === 'concept' && (
                              <button
                                onClick={() => runStage('concept')}
                                disabled={Boolean(busy)}
                                className="w-full text-xs py-1.5 rounded bg-teal-500 hover:bg-teal-400 text-slate-950 font-semibold"
                              >
                                {busy === 'stage-concept' ? 'Running...' : passed ? 'Re-run Concept' : 'Run Concept'}
                              </button>
                            )}
                            {st === 'outline' && (
                              <button
                                onClick={() => runStage('outline')}
                                disabled={Boolean(busy)}
                                className="w-full text-xs py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-white font-medium border border-slate-700"
                              >
                                {busy === 'stage-outline' ? 'Running...' : 'Run Outline'}
                              </button>
                            )}
                            {st === 'beat_plan' && (
                              <button
                                onClick={() => runStage('beat-plan')}
                                disabled={Boolean(busy)}
                                className="w-full text-xs py-1.5 rounded bg-slate-800 hover:bg-slate-700 text-white font-medium border border-slate-700"
                              >
                                {busy === 'stage-beat-plan'
                                  ? 'Chunking...'
                                  : `Plan ${project.target_beats} Beats`}
                              </button>
                            )}
                            {st === 'beat_draft' && (
                              <button
                                onClick={() => draftBeat()}
                                disabled={Boolean(busy)}
                                className="w-full text-xs py-1.5 rounded bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-semibold"
                              >
                                {busy === 'draft-next' ? 'Drafting...' : 'Draft Next Beat'}
                              </button>
                            )}
                          </div>
                        )
                      })}
                    </div>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
                    <div className="md:col-span-5 bg-slate-900 border border-slate-800 rounded-xl p-4">
                      <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">
                        Beats ({beats.length})
                      </h3>
                      <div className="space-y-1.5 max-h-[460px] overflow-y-auto pr-1">
                        {beats.length === 0 && (
                          <p className="text-xs text-slate-500">
                            Pass Concept → Outline → Plan Beats to generate 150–250 beats.
                          </p>
                        )}
                        {beats.map((b) => (
                          <button
                            key={b.beat_index}
                            onClick={() => setSelectedBeatIdx(b.beat_index)}
                            className={`w-full text-left p-2.5 rounded-lg border text-xs transition-colors ${
                              activeBeat?.beat_index === b.beat_index
                                ? 'bg-teal-500/10 border-teal-500/50 text-white'
                                : 'bg-slate-950 border-slate-800 text-slate-300 hover:border-slate-700'
                            }`}
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-mono text-[11px] text-teal-400">
                                #{b.beat_index} Ch.{b.chapter_number} {b.is_final ? '(FINAL)' : ''}
                              </span>
                              <span
                                className={`text-[10px] px-1.5 py-0.5 rounded font-mono ${
                                  b.status === 'committed'
                                    ? 'bg-emerald-500/15 text-emerald-300'
                                    : b.status === 'failed'
                                      ? 'bg-rose-500/15 text-rose-300'
                                      : 'bg-slate-800 text-slate-400'
                                }`}
                              >
                                {b.status} · {b.word_count}w
                              </span>
                            </div>
                            <div className="truncate mt-1 text-slate-200">{b.title}</div>
                          </button>
                        ))}
                      </div>
                    </div>

                    <div className="md:col-span-7 bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-3">
                      {activeBeat ? (
                        <>
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <h3 className="text-sm font-semibold text-white">
                                Beat #{activeBeat.beat_index}: {activeBeat.title}
                              </h3>
                              <p className="text-xs text-slate-400 mt-0.5">
                                {activeBeat.objective}
                              </p>
                            </div>
                            <button
                              onClick={() => draftBeat(activeBeat.beat_index)}
                              disabled={Boolean(busy)}
                              className="shrink-0 text-xs px-3 py-1.5 rounded bg-teal-500 hover:bg-teal-400 text-slate-950 font-semibold"
                            >
                              {busy === `draft-${activeBeat.beat_index}`
                                ? 'Drafting...'
                                : activeBeat.status === 'committed'
                                  ? 'Re-Draft Beat'
                                  : 'Draft Beat'}
                            </button>
                          </div>

                          <div className="flex flex-wrap gap-3 text-[11px] font-mono text-slate-400">
                            <span>Floor: ≥{project.min_words}w</span>
                            <span>Actual: {activeBeat.word_count}w</span>
                            <span>Attempts: {activeBeat.attempts}</span>
                            <span>
                              Wrap-up: {activeBeat.is_final ? 'Allowed (Final Beat)' : 'FORBIDDEN'}
                            </span>
                          </div>

                          {activeBeat.lint_report?.violations &&
                            activeBeat.lint_report.violations.length > 0 && (
                              <div className="bg-rose-950/50 border border-rose-800/60 rounded-lg p-3 space-y-1">
                                <p className="text-xs font-semibold text-rose-300">
                                  Last Anti-LLM Style Gate Violations:
                                </p>
                                {activeBeat.lint_report.violations.map((v, i) => (
                                  <p key={i} className="text-xs text-rose-200 font-mono">
                                    [{v.code}] {v.message}
                                  </p>
                                ))}
                              </div>
                            )}

                          <div className="bg-slate-950 border border-slate-800 rounded-lg p-4 max-h-[360px] overflow-y-auto text-sm leading-relaxed text-slate-200 whitespace-pre-wrap font-serif">
                            {activeBeat.prose ||
                              'Not drafted yet. Click "Draft Beat" to generate with Rolling State Ledger + Verbatim Prose Anchor + Anti-LLM Style Gate.'}
                          </div>
                        </>
                      ) : (
                        <p className="text-xs text-slate-500">No beat selected yet.</p>
                      )}
                    </div>
                  </div>
                </>
              )}
            </div>
          </div>
        )}

        {/* TAB: ROLLING STATE LEDGER & PROSE ANCHOR */}
        {activeTab === 'ledger' && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
              <h2 className="text-sm font-semibold text-white">
                SQLite Rolling State Ledger (Locked Continuity)
              </h2>

              {project ? (
                <>
                  <form onSubmit={addLedgerEntry} className="space-y-2.5">
                    <div className="grid grid-cols-3 gap-2">
                      <select
                        value={ledgerCat}
                        onChange={(e) => setLedgerCat(e.target.value)}
                        className="bg-slate-950 border border-slate-700 rounded-md px-2.5 py-2 text-xs text-white"
                      >
                        {LEDGER_CATEGORIES.map((c) => (
                          <option key={c} value={c}>
                            {c}
                          </option>
                        ))}
                      </select>
                      <input
                        value={ledgerKey}
                        onChange={(e) => setLedgerKey(e.target.value)}
                        placeholder="Locked Term / Fact Key"
                        required
                        className="col-span-2 bg-slate-950 border border-slate-700 rounded-md px-2.5 py-2 text-xs text-white"
                      />
                    </div>
                    <input
                      value={ledgerDep}
                      onChange={(e) => setLedgerDep(e.target.value)}
                      placeholder="Depends on (optional beat / premise key)"
                      className="w-full bg-slate-950 border border-slate-700 rounded-md px-2.5 py-2 text-xs text-white"
                    />
                    <textarea
                      value={ledgerVal}
                      onChange={(e) => setLedgerVal(e.target.value)}
                      placeholder="Exact definition, timeline anchor, or argument dependency that Qwen must never contradict..."
                      rows={2}
                      required
                      className="w-full bg-slate-950 border border-slate-700 rounded-md px-2.5 py-2 text-xs text-white"
                    />
                    <button
                      type="submit"
                      disabled={busy === 'add-ledger'}
                      className="bg-teal-500 hover:bg-teal-400 text-slate-950 font-semibold text-xs px-4 py-2 rounded-md"
                    >
                      Lock Into SQLite Ledger
                    </button>
                  </form>

                  <div className="space-y-2 max-h-96 overflow-y-auto pt-2">
                    {ledger.length === 0 && (
                      <p className="text-xs text-slate-500">
                        No locked entries yet. Add definitions, timeline events, or argument dependencies above.
                      </p>
                    )}
                    {ledger.map((item) => (
                      <div
                        key={item.id}
                        className="p-3 bg-slate-950 border border-slate-800 rounded-lg flex items-start justify-between gap-3"
                      >
                        <div className="text-xs">
                          <span className="font-mono text-teal-400 uppercase text-[10px]">
                            [{item.category}]
                          </span>{' '}
                          <span className="font-semibold text-white">{item.entry_key}</span>
                          {item.depends_on && (
                            <span className="ml-2 text-[10px] font-mono text-slate-400">
                              depends: {item.depends_on}
                            </span>
                          )}
                          <p className="text-slate-300 mt-1">{item.entry_value}</p>
                        </div>
                        <button
                          onClick={() => deleteLedgerEntry(item.id)}
                          className="text-slate-500 hover:text-rose-400 p-1"
                          title="Delete ledger entry"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    ))}
                  </div>
                </>
              ) : (
                <p className="text-xs text-slate-500">Select a book project first.</p>
              )}
            </div>

            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-white">
                  Verbatim Prose Anchor (~{project?.prose_anchor_words || 1500} words)
                </h2>
                <span className="text-xs font-mono text-teal-400">
                  {detail?.prose_anchor_word_count || 0} words active
                </span>
              </div>
              <p className="text-xs text-slate-400">
                Fed verbatim (never summarized) into local Qwen before drafting the next beat so cadence and continuity stay intact.
              </p>
              <div className="bg-slate-950 border border-slate-800 rounded-lg p-4 max-h-[460px] overflow-y-auto text-xs leading-relaxed text-slate-300 whitespace-pre-wrap font-serif">
                {detail?.prose_anchor_preview ||
                  'No committed beats yet. Once Beat #1 passes the Anti-LLM Style Gate, its verbatim prose appears here.'}
              </div>
            </div>
          </div>
        )}

        {/* TAB: 500-WORD SMOKE TEST & ANTI-LLM STYLE GATE */}
        {activeTab === 'lint' && (
          <div className="space-y-6">
            <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-sm font-semibold text-white">
                    500-Word Topic Smoke Test (Local Qwen + Anti-LLM Style Gate)
                  </h2>
                  <p className="text-xs text-slate-400">
                    Test local Qwen end-to-end anytime on any topic (or leave blank to pick a random topic automatically).
                  </p>
                </div>
                <button
                  type="button"
                  onClick={pickRandomSmokeTopic}
                  className="text-xs px-3 py-1.5 rounded-md bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-200"
                >
                  Pick Random Topic
                </button>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
                <input
                  value={qtTopic}
                  onChange={(e) => setQtTopic(e.target.value)}
                  placeholder="Enter any topic or leave blank for a random one..."
                  className="sm:col-span-3 bg-slate-950 border border-slate-700 rounded-md px-3 py-2 text-xs text-white"
                />
                <input
                  type="number"
                  min={200}
                  max={1200}
                  step={50}
                  value={qtMinWords}
                  onChange={(e) => setQtMinWords(Number(e.target.value))}
                  title="Minimum Word Floor"
                  className="bg-slate-950 border border-slate-700 rounded-md px-3 py-2 text-xs text-white font-mono"
                />
              </div>

              <button
                type="button"
                onClick={runQuickSmokeTest}
                disabled={busy === 'quick-test'}
                className="bg-teal-500 hover:bg-teal-400 disabled:opacity-50 text-slate-950 font-semibold text-xs px-4 py-2 rounded-md"
              >
                {busy === 'quick-test' ? 'Generating via Local Qwen...' : `Run ${qtMinWords}-Word Qwen Test`}
              </button>

              {qtResult && (
                <div
                  className={`p-4 rounded-lg border space-y-2 ${
                    qtResult.passed
                      ? 'bg-emerald-950/40 border-emerald-700/60'
                      : 'bg-rose-950/40 border-rose-700/60'
                  }`}
                >
                  <div className="text-xs font-mono text-slate-200">
                    {qtResult.passed ? 'PASSED Style Gate' : 'REJECTED'} · {qtResult.word_count} words ·{' '}
                    {qtResult.attempts} attempt(s) · {qtResult.model}
                  </div>
                  <div className="text-xs text-teal-300 font-semibold">Topic: {qtResult.topic}</div>
                  <div className="bg-slate-950 border border-slate-800 rounded p-3 max-h-80 overflow-y-auto text-sm leading-relaxed text-slate-200 whitespace-pre-wrap font-serif">
                    {qtResult.prose}
                  </div>
                </div>
              )}
            </div>

          <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 space-y-4">
            <h2 className="text-sm font-semibold text-white">
              Deterministic Anti-LLM Style Gate Linter (Instant Python Check)
            </h2>
            <textarea
              value={lintSample}
              onChange={(e) => setLintSample(e.target.value)}
              rows={8}
              placeholder="Paste any beat prose here to test it against the active Python Anti-LLM Style Gate..."
              className="w-full bg-slate-950 border border-slate-700 rounded-lg p-3 text-xs text-slate-100 font-serif"
            />
            <div className="flex items-center justify-between gap-3">
              <label className="flex items-center gap-2 text-xs text-slate-300">
                <input
                  type="checkbox"
                  checked={lintIsFinal}
                  onChange={(e) => setLintIsFinal(e.target.checked)}
                />
                Treat as final beat (allows earned concluding closure)
              </label>
              <button
                onClick={runStyleLintTest}
                disabled={!project || !lintSample.trim() || busy === 'lint-test'}
                className="bg-teal-500 hover:bg-teal-400 disabled:opacity-50 text-slate-950 font-semibold text-xs px-4 py-2 rounded-md"
              >
                Run Style Gate Linter
              </button>
            </div>

            {lintResult && (
              <div
                className={`p-4 rounded-lg border ${
                  lintResult.passed
                    ? 'bg-emerald-950/40 border-emerald-700/60'
                    : 'bg-rose-950/40 border-rose-700/60'
                }`}
              >
                <div className="text-sm font-semibold mb-2">
                  {lintResult.passed ? 'PASSED Style Gate' : 'REJECTED by Style Gate'} —{' '}
                  {lintResult.word_count} words
                </div>
                {lintResult.violations.length > 0 && (
                  <ul className="space-y-1 text-xs font-mono text-rose-200">
                    {lintResult.violations.map((v, i) => (
                      <li key={i}>
                        [{v.code}] {v.message}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </div>
          </div>
        )}
      </main>
    </div>
  )
}
