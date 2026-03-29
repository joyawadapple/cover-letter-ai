import type { StepName, StepState } from '../../types'

const STEPS: { key: StepName; label: string; icon: string }[] = [
  { key: 'questionnaire', label: 'Questionnaire', icon: '📋' },
  { key: 'research', label: 'Research', icon: '🔍' },
  { key: 'distillation', label: 'Distil Context', icon: '⚗️' },
  { key: 'generation', label: 'Write Letter', icon: '✍️' },
  { key: 'evaluation', label: 'Evaluate', icon: '📊' },
]

interface Props {
  steps: Record<StepName, StepState>
  activeStep: StepName | null
}

function StatusDot({ status }: { status: StepState['status'] }) {
  if (status === 'complete') {
    return (
      <div className="w-6 h-6 rounded-full bg-emerald-500 flex items-center justify-center flex-shrink-0">
        <svg className="w-3 h-3 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={3}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
        </svg>
      </div>
    )
  }
  if (status === 'running') {
    return (
      <div className="w-6 h-6 rounded-full border-2 border-blue-400 flex-shrink-0 relative">
        <div className="absolute inset-0 rounded-full border-2 border-blue-400 animate-ping opacity-60" />
      </div>
    )
  }
  if (status === 'error') {
    return (
      <div className="w-6 h-6 rounded-full bg-red-500 flex items-center justify-center flex-shrink-0">
        <span className="text-white text-xs font-bold">!</span>
      </div>
    )
  }
  return (
    <div className="w-6 h-6 rounded-full border-2 border-slate-600 flex-shrink-0" />
  )
}

export function PipelinePanel({ steps, activeStep }: Props) {
  return (
    <div className="flex flex-col gap-1 p-4">
      <h2 className="text-xs font-semibold uppercase tracking-widest text-slate-400 mb-3">
        Pipeline
      </h2>
      {STEPS.map((step, idx) => {
        const state = steps[step.key]
        const isActive = step.key === activeStep
        return (
          <div
            key={step.key}
            className={`flex items-center gap-3 rounded-lg px-3 py-2.5 transition-colors ${
              isActive ? 'bg-slate-800' : 'hover:bg-slate-800/50'
            }`}
          >
            <StatusDot status={state.status} />
            <div className="min-w-0 flex-1">
              <div className={`text-sm font-medium ${
                state.status === 'complete' ? 'text-slate-300' :
                state.status === 'running' ? 'text-blue-300' :
                state.status === 'error' ? 'text-red-400' :
                'text-slate-500'
              }`}>
                {step.icon} {step.label}
              </div>
              {state.duration_ms !== undefined && (
                <div className="text-xs text-slate-500 mt-0.5">
                  {(state.duration_ms / 1000).toFixed(1)}s
                </div>
              )}
            </div>
          </div>
        )
      })}
    </div>
  )
}
