import { useCallback, useEffect, useReducer, useRef, useState } from 'react'
import { api } from './api/client'
import { FollowUpCards } from './components/Questionnaire/FollowUpCards'
import { QuestionnaireForm } from './components/Questionnaire/QuestionnaireForm'
import { PipelinePanel } from './components/PipelinePanel/PipelinePanel'
import { LogStream } from './components/LogStream/LogStream'
import { MetricsPanel } from './components/MetricsPanel/MetricsPanel'
import { CoverLetterViewer } from './components/CoverLetterViewer/CoverLetterViewer'
import { useSSE } from './hooks/useSSE'
import type {
  AppState,
  FollowUpQuestion,
  LiveMetrics,
  LogEntry,
  PipelineState,
  Question,
  QualityScores,
  SSEEvent,
  StepName,
  StepState,
} from './types'

// ─── Initial state helpers ────────────────────────────────────────────────────

const STEP_NAMES: StepName[] = ['questionnaire', 'research', 'distillation', 'generation', 'evaluation']

function initSteps(): Record<StepName, StepState> {
  return Object.fromEntries(
    STEP_NAMES.map((s) => [s, { status: 'pending' as const }])
  ) as Record<StepName, StepState>
}

function initMetrics(): LiveMetrics {
  return {
    totalTokensIn: 0,
    totalTokensOut: 0,
    totalDurationMs: 0,
    wordCount: 0,
    streamingTps: 0,
    qualityScore: null,
    stepMetrics: {},
  }
}

function initPipelineState(): PipelineState {
  return {
    steps: initSteps(),
    logs: [],
    metrics: initMetrics(),
    letterContent: '',
    isLetterComplete: false,
    quality: null,
    contextIntelligence: null,
  }
}

// ─── App component ────────────────────────────────────────────────────────────

export default function App() {
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [phase, setPhase] = useState<'idle' | 'questionnaire-initial' | 'questionnaire-followup' | 'running' | 'complete'>('idle')
  const [questions, setQuestions] = useState<Question[]>([])
  const [followupQuestions, setFollowupQuestions] = useState<FollowUpQuestion[]>([])
  const [initialAnswers, setInitialAnswers] = useState<Record<string, string>>({})
  const [pipelineState, setPipelineState] = useState<PipelineState>(initPipelineState())
  const [tone, setTone] = useState('professional')
  const [isLoading, setIsLoading] = useState(false)
  const [sseUrl, setSseUrl] = useState<string | null>(null)
  const [activeStep, setActiveStep] = useState<StepName | null>(null)
  const logIdRef = useRef(0)

  // ── SSE event handler ──────────────────────────────────────────────────────

  const handleSSEEvent = useCallback((event: SSEEvent) => {
    if (event.type === 'ping') return

    setPipelineState((prev) => {
      const next = { ...prev }

      if (event.type === 'step_start') {
        setActiveStep(event.step as StepName)
        next.steps = {
          ...prev.steps,
          [event.step]: { status: 'running' },
        }
        next.logs = addLog(prev.logs, 'info', event.message, logIdRef)
      }

      else if (event.type === 'step_complete') {
        next.steps = {
          ...prev.steps,
          [event.step]: {
            status: 'complete',
            duration_ms: event.duration_ms,
            metadata: event.metadata,
          },
        }
        if (event.step === 'questionnaire') {
          next.steps['questionnaire'] = { status: 'complete', duration_ms: 0 }
        }
      }

      else if (event.type === 'log') {
        next.logs = addLog(prev.logs, event.level as any, event.message, logIdRef)
      }

      else if (event.type === 'metrics_update') {
        const s = event.step as StepName
        next.metrics = {
          ...prev.metrics,
          totalTokensIn: prev.metrics.totalTokensIn + (event.tokens_in as number || 0),
          totalTokensOut: prev.metrics.totalTokensOut + (event.tokens_out as number || 0),
          stepMetrics: {
            ...prev.metrics.stepMetrics,
            [s]: {
              tokens_in: event.tokens_in as number || 0,
              tokens_out: event.tokens_out as number || 0,
              latency_ms: event.latency_ms as number || 0,
            },
          },
        }
        if (event.step === 'generation') {
          next.metrics = {
            ...next.metrics,
            wordCount: event.word_count as number || prev.metrics.wordCount,
            streamingTps: event.tps as number || prev.metrics.streamingTps,
          }
        }
      }

      else if (event.type === 'letter_token') {
        next.letterContent = prev.letterContent + event.token
      }

      else if (event.type === 'letter_reset') {
        next.letterContent = ''
      }

      else if (event.type === 'context_result') {
        next.contextIntelligence = {
          confidence: event.confidence,
          sources_used: event.sources_used,
          sources_rejected: event.sources_rejected,
          rejection_reasons: event.rejection_reasons,
          products_services: event.products_services,
          culture_signals: event.culture_signals,
          role_signals: event.role_signals,
          company_description: event.company_description,
          industry: event.industry,
        }
      }

      else if (event.type === 'quality_result') {
        const q: QualityScores = {
          personalization: event.personalization,
          personalization_note: event.personalization_note,
          relevance: event.relevance,
          relevance_note: event.relevance_note,
          authenticity: event.authenticity,
          authenticity_note: event.authenticity_note,
          overall: event.overall,
          suggestions: event.suggestions,
        }
        next.quality = q
        next.metrics = { ...next.metrics, qualityScore: event.overall }
      }

      else if (event.type === 'complete') {
        next.isLetterComplete = true
        setActiveStep(null)
        setPhase('complete')
        setSseUrl(null)
        if (!event.error) {
          next.metrics = {
            ...next.metrics,
            totalDurationMs: event.total_duration_ms || next.metrics.totalDurationMs,
            wordCount: event.word_count || next.metrics.wordCount,
          }
        }
      }

      else if (event.type === 'error') {
        next.logs = addLog(prev.logs, 'error', `[${event.step}] ${event.message}`, logIdRef)
        if ((event as any).step !== 'pipeline') {
          // step-level error — mark it
          next.steps = {
            ...prev.steps,
            [(event as any).step]: { status: 'error' },
          }
        }
      }

      return next
    })
  }, [])

  // SSE connection active during 'running' phase
  useSSE(sseUrl, handleSSEEvent, sseUrl !== null)

  // ── Handlers ───────────────────────────────────────────────────────────────

  async function handleStart() {
    setIsLoading(true)
    try {
      const { session_id } = await api.createSession()
      setSessionId(session_id)
      const qResp = await api.getQuestionnaire(session_id)
      setQuestions(qResp.questions)
      setPhase('questionnaire-initial')
    } catch (err) {
      console.error(err)
    } finally {
      setIsLoading(false)
    }
  }

  async function handleInitialSubmit(answers: Record<string, string>) {
    if (!sessionId) return
    setIsLoading(true)
    setInitialAnswers(answers)
    try {
      const resp = await api.submitAnswers(sessionId, 'initial', answers)
      setFollowupQuestions(resp.followup_questions)
      setPhase('questionnaire-followup')
    } catch (err) {
      console.error(err)
    } finally {
      setIsLoading(false)
    }
  }

  async function handleFollowupSubmit(answers: Record<string, string>) {
    if (!sessionId) return
    setIsLoading(true)
    try {
      await api.submitAnswers(sessionId, 'followup', answers)

      // Reset pipeline state and kick off
      const freshState = initPipelineState()
      freshState.steps['questionnaire'] = { status: 'complete', duration_ms: 0 }
      setPipelineState(freshState)
      setPhase('running')
      setActiveStep('research')
      setSseUrl(`/api/pipeline/${sessionId}/stream`)
      await api.runPipeline(sessionId, tone)
    } catch (err) {
      console.error(err)
    } finally {
      setIsLoading(false)
    }
  }

  async function handleRegenerate() {
    if (!sessionId) return

    // Reset only generation state
    setPipelineState((prev) => ({
      ...prev,
      steps: {
        ...prev.steps,
        generation: { status: 'pending' },
        evaluation: { status: 'pending' },
      },
      logs: [],
      letterContent: '',
      isLetterComplete: false,
      quality: null,
      metrics: {
        ...prev.metrics,
        qualityScore: null,
        wordCount: 0,
        streamingTps: 0,
      },
    }))
    setPhase('running')
    setActiveStep('generation')
    setSseUrl(`/api/pipeline/${sessionId}/stream`)
    await api.regenerate(sessionId, tone)
  }

  function handleNewSession() {
    setSessionId(null)
    setPhase('idle')
    setQuestions([])
    setFollowupQuestions([])
    setInitialAnswers({})
    setPipelineState(initPipelineState())
    setTone('professional')
    setSseUrl(null)
    setActiveStep(null)
  }

  function clearLogs() {
    setPipelineState((prev) => ({ ...prev, logs: [] }))
  }

  const isRunning = phase === 'running'

  // ── Render ─────────────────────────────────────────────────────────────────

  return (
    <div className="h-screen flex flex-col bg-slate-950 overflow-hidden">
      {/* Header */}
      <header className="flex items-center justify-between px-6 py-3 border-b border-slate-800 flex-shrink-0">
        <div className="flex items-center gap-3">
          <div className="w-7 h-7 rounded-lg bg-gradient-to-br from-blue-500 to-violet-600 flex items-center justify-center text-white text-xs font-bold">
            AI
          </div>
          <span className="font-semibold text-slate-100">Cover Letter Coauthor</span>
          {sessionId && (
            <span className="text-xs font-mono text-slate-600 bg-slate-800 px-2 py-0.5 rounded">
              {sessionId.slice(0, 8)}
            </span>
          )}
        </div>
        {sessionId && (
          <button
            onClick={handleNewSession}
            className="text-xs text-slate-500 hover:text-slate-300 transition-colors"
          >
            + New Session
          </button>
        )}
      </header>

      {/* Idle landing */}
      {phase === 'idle' && (
        <div className="flex-1 flex items-center justify-center">
          <div className="text-center max-w-md animate-fade-in">
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-blue-500 to-violet-600 flex items-center justify-center text-3xl mx-auto mb-6">
              ✍️
            </div>
            <h1 className="text-3xl font-semibold text-slate-100 mb-3">AI Cover Letter Coauthor</h1>
            <p className="text-slate-400 mb-8 text-sm leading-relaxed">
              Answer a few questions. Our AI researches the company, distils what matters,
              and writes a personalised cover letter — streamed live with full observability.
            </p>
            <div className="flex gap-3 justify-center text-xs text-slate-500 mb-8">
              <span className="flex items-center gap-1.5"><span className="w-1.5 h-1.5 rounded-full bg-blue-400" />Adaptive questionnaire</span>
              <span className="flex items-center gap-1.5"><span className="w-1.5 h-1.5 rounded-full bg-violet-400" />Live web research</span>
              <span className="flex items-center gap-1.5"><span className="w-1.5 h-1.5 rounded-full bg-emerald-400" />Quality scoring</span>
            </div>
            <button
              onClick={handleStart}
              disabled={isLoading}
              className="px-8 py-3 bg-blue-600 hover:bg-blue-500 disabled:bg-slate-700 rounded-xl text-white font-medium transition-colors"
            >
              {isLoading ? 'Starting...' : 'Get Started'}
            </button>
          </div>
        </div>
      )}

      {/* Questionnaire phases */}
      {(phase === 'questionnaire-initial' || phase === 'questionnaire-followup') && (
        <div className="flex-1 overflow-y-auto scrollbar-thin">
          {phase === 'questionnaire-initial' && (
            <QuestionnaireForm
              questions={questions}
              onSubmit={handleInitialSubmit}
              isLoading={isLoading}
              title="Tell us about yourself"
              subtitle="We'll use this to personalise your cover letter. Takes about 2 minutes."
            />
          )}
          {phase === 'questionnaire-followup' && (
            <FollowUpCards
              questions={followupQuestions}
              onSubmit={handleFollowupSubmit}
              isLoading={isLoading}
            />
          )}
        </div>
      )}

      {/* 3-panel pipeline view */}
      {(phase === 'running' || phase === 'complete') && (
        <div className="flex-1 flex flex-col min-h-0">
          {/* Main 3-column area */}
          <div className="flex flex-1 min-h-0 divide-x divide-slate-800">
            {/* Left: Pipeline steps */}
            <div className="w-52 flex-shrink-0 overflow-y-auto scrollbar-thin">
              <PipelinePanel steps={pipelineState.steps} activeStep={activeStep} />
            </div>

            {/* Center: Cover letter */}
            <div className="flex-1 min-w-0">
              {pipelineState.letterContent || phase === 'complete' ? (
                <CoverLetterViewer
                  content={pipelineState.letterContent}
                  isStreaming={isRunning && !pipelineState.isLetterComplete}
                  isComplete={pipelineState.isLetterComplete}
                  quality={pipelineState.quality}
                  contextIntelligence={pipelineState.contextIntelligence}
                  tone={tone}
                  onToneChange={setTone}
                  onRegenerate={handleRegenerate}
                />
              ) : (
                <div className="flex items-center justify-center h-full text-slate-600 text-sm">
                  <div className="text-center">
                    <div className="text-4xl mb-3">⚗️</div>
                    <p>Pipeline running — letter will appear here once generation starts</p>
                  </div>
                </div>
              )}
            </div>

            {/* Right: Metrics */}
            <div className="w-52 flex-shrink-0 overflow-y-auto scrollbar-thin">
              <MetricsPanel metrics={pipelineState.metrics} isRunning={isRunning} />
            </div>
          </div>

          {/* Bottom: Log stream */}
          <div className="h-36 flex-shrink-0 border-t border-slate-800">
            <LogStream logs={pipelineState.logs} onClear={clearLogs} />
          </div>
        </div>
      )}
    </div>
  )
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

function addLog(
  logs: LogEntry[],
  level: LogEntry['level'],
  message: string,
  idRef: React.MutableRefObject<number>
): LogEntry[] {
  const now = new Date()
  const timestamp = `${now.getHours().toString().padStart(2, '0')}:${now.getMinutes().toString().padStart(2, '0')}:${now.getSeconds().toString().padStart(2, '0')}`
  const entry: LogEntry = { id: ++idRef.current, level, message, timestamp }
  const next = [...logs, entry]
  return next.length > 200 ? next.slice(-200) : next
}
