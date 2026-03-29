// ─── Session ─────────────────────────────────────────────────────────────────

export interface SessionCreateResponse {
  session_id: string
}

// ─── Questionnaire ───────────────────────────────────────────────────────────

export interface Question {
  key: string
  label: string
  placeholder: string
  required: boolean
  input_type: 'text' | 'textarea' | 'number'
}

export interface QuestionnaireResponse {
  phase: string
  questions: Question[]
}

export interface FollowUpQuestion {
  key: string
  question: string
  context: string
}

export interface SubmitAnswersResponse {
  phase: 'followup' | 'ready'
  followup_questions: FollowUpQuestion[]
  message: string
}

// ─── Pipeline SSE Events ─────────────────────────────────────────────────────

export type StepName = 'questionnaire' | 'research' | 'distillation' | 'generation' | 'evaluation'
export type StepStatus = 'pending' | 'running' | 'complete' | 'error'
export type LogLevel = 'info' | 'warn' | 'ok' | 'error'

export interface StepStartEvent {
  type: 'step_start'
  step: StepName
  message: string
}

export interface LogEvent {
  type: 'log'
  level: LogLevel
  message: string
}

export interface StepCompleteEvent {
  type: 'step_complete'
  step: StepName
  duration_ms: number
  metadata: Record<string, unknown>
}

export interface MetricsUpdateEvent {
  type: 'metrics_update'
  step: StepName
  tokens_in: number
  tokens_out: number
  latency_ms: number
  [key: string]: unknown
}

export interface LetterTokenEvent {
  type: 'letter_token'
  token: string
}

export interface LetterResetEvent {
  type: 'letter_reset'
}

export interface QualityResultEvent {
  type: 'quality_result'
  personalization: number
  personalization_note: string
  relevance: number
  relevance_note: string
  authenticity: number
  authenticity_note: string
  overall: number
  suggestions: string[]
}

export interface ContextResultEvent {
  type: 'context_result'
  confidence: number
  sources_used: number
  sources_rejected: number
  rejection_reasons: string[]
  products_services: string[]
  culture_signals: string[]
  role_signals: string[]
  company_description: string
  industry: string
}

export interface ContextIntelligence {
  confidence: number
  sources_used: number
  sources_rejected: number
  rejection_reasons: string[]
  products_services: string[]
  culture_signals: string[]
  role_signals: string[]
  company_description: string
  industry: string
}

export interface CompleteEvent {
  type: 'complete'
  total_tokens?: number
  total_duration_ms?: number
  word_count?: number
  error?: boolean
}

export interface ErrorEvent {
  type: 'error'
  step: string
  message: string
}

export interface PingEvent {
  type: 'ping'
}

export type SSEEvent =
  | StepStartEvent
  | LogEvent
  | StepCompleteEvent
  | MetricsUpdateEvent
  | LetterTokenEvent
  | LetterResetEvent
  | QualityResultEvent
  | ContextResultEvent
  | CompleteEvent
  | ErrorEvent
  | PingEvent

// ─── App State ───────────────────────────────────────────────────────────────

export interface LogEntry {
  id: number
  level: LogLevel
  message: string
  timestamp: string
}

export interface StepState {
  status: StepStatus
  duration_ms?: number
  metadata?: Record<string, unknown>
}

export interface LiveMetrics {
  totalTokensIn: number
  totalTokensOut: number
  totalDurationMs: number
  wordCount: number
  streamingTps: number
  qualityScore: number | null
  stepMetrics: Partial<Record<StepName, { tokens_in: number; tokens_out: number; latency_ms: number }>>
}

export interface QualityScores {
  personalization: number
  personalization_note: string
  relevance: number
  relevance_note: string
  authenticity: number
  authenticity_note: string
  overall: number
  suggestions: string[]
}

export interface PipelineState {
  steps: Record<StepName, StepState>
  logs: LogEntry[]
  metrics: LiveMetrics
  letterContent: string
  isLetterComplete: boolean
  quality: QualityScores | null
  contextIntelligence: ContextIntelligence | null
}

export type AppPhase = 'idle' | 'questionnaire' | 'running' | 'complete'

export interface AppState {
  phase: AppPhase
  sessionId: string | null
  questionPhase: 'initial' | 'followup' | 'ready'
  initialAnswers: Record<string, string>
  followupQuestions: FollowUpQuestion[]
  pipelineState: PipelineState
}
