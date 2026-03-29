import { useEffect, useState } from 'react'
import type { LiveMetrics, StepName } from '../../types'

interface Props {
  metrics: LiveMetrics
  isRunning: boolean
}

function MetricCard({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="bg-slate-800/60 rounded-lg p-3 border border-slate-700/50">
      <div className="text-xs text-slate-500 uppercase tracking-wider mb-1">{label}</div>
      <div className="text-lg font-semibold text-slate-100 font-mono">{value}</div>
      {sub && <div className="text-xs text-slate-500 mt-0.5">{sub}</div>}
    </div>
  )
}

function formatMs(ms: number): string {
  if (ms < 1000) return `${Math.round(ms)}ms`
  return `${(ms / 1000).toFixed(1)}s`
}

function formatTokens(n: number): string {
  if (n >= 1000) return `${(n / 1000).toFixed(1)}k`
  return String(n)
}

export function MetricsPanel({ metrics, isRunning }: Props) {
  const [elapsed, setElapsed] = useState(0)

  useEffect(() => {
    if (!isRunning) return
    const start = Date.now() - metrics.totalDurationMs
    const interval = setInterval(() => setElapsed(Date.now() - start), 100)
    return () => clearInterval(interval)
  }, [isRunning, metrics.totalDurationMs])

  const displayTime = isRunning ? elapsed : metrics.totalDurationMs

  const stepKeys: StepName[] = ['research', 'distillation', 'generation', 'evaluation']

  return (
    <div className="flex flex-col p-4 gap-3">
      <h2 className="text-xs font-semibold uppercase tracking-widest text-slate-400">
        Live Metrics
      </h2>

      <div className="grid grid-cols-2 gap-2">
        <MetricCard
          label="Total Time"
          value={formatMs(displayTime)}
        />
        <MetricCard
          label="Quality"
          value={metrics.qualityScore !== null ? `${metrics.qualityScore.toFixed(1)}/10` : '—'}
        />
        <MetricCard
          label="Tokens ↑"
          value={formatTokens(metrics.totalTokensIn)}
          sub="input"
        />
        <MetricCard
          label="Tokens ↓"
          value={formatTokens(metrics.totalTokensOut)}
          sub="output"
        />
        {metrics.wordCount > 0 && (
          <MetricCard
            label="Words"
            value={String(metrics.wordCount)}
            sub="in letter"
          />
        )}
        {metrics.streamingTps > 0 && (
          <MetricCard
            label="Speed"
            value={`${metrics.streamingTps.toFixed(0)}`}
            sub="tok/s"
          />
        )}
      </div>

      {/* Per-step breakdown */}
      {Object.keys(metrics.stepMetrics).length > 0 && (
        <div className="mt-2">
          <div className="text-xs text-slate-500 uppercase tracking-wider mb-2">Step Breakdown</div>
          <div className="space-y-1.5">
            {stepKeys.map((step) => {
              const s = metrics.stepMetrics[step]
              if (!s) return null
              return (
                <div key={step} className="text-xs">
                  <div className="flex justify-between text-slate-400 capitalize mb-0.5">
                    <span>{step}</span>
                    <span className="font-mono">{formatMs(s.latency_ms)}</span>
                  </div>
                  {(s.tokens_in + s.tokens_out) > 0 && (
                    <div className="text-slate-600 font-mono">
                      {formatTokens(s.tokens_in)}↑ {formatTokens(s.tokens_out)}↓
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        </div>
      )}
    </div>
  )
}
