import { useEffect, useRef } from 'react'
import type { LogEntry } from '../../types'

interface Props {
  logs: LogEntry[]
  onClear: () => void
}

const LEVEL_STYLES: Record<string, string> = {
  info: 'text-blue-400',
  warn: 'text-yellow-400',
  ok: 'text-emerald-400',
  error: 'text-red-400',
}

const LEVEL_PREFIX: Record<string, string> = {
  info: 'INFO ',
  warn: 'WARN ',
  ok: 'OK   ',
  error: 'ERR  ',
}

export function LogStream({ logs, onClear }: Props) {
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [logs.length])

  return (
    <div className="flex flex-col h-full">
      <div className="flex items-center justify-between px-4 py-2 border-b border-slate-800">
        <div className="flex items-center gap-2">
          <div className="w-2 h-2 rounded-full bg-emerald-500" />
          <span className="text-xs font-mono text-slate-400 uppercase tracking-widest">Terminal Log</span>
        </div>
        <button
          onClick={onClear}
          className="text-xs text-slate-600 hover:text-slate-400 transition-colors font-mono"
        >
          [clear]
        </button>
      </div>
      <div className="flex-1 overflow-y-auto scrollbar-thin px-4 py-2 font-mono text-xs space-y-0.5">
        {logs.length === 0 ? (
          <span className="text-slate-700">Waiting for pipeline to start...</span>
        ) : (
          logs.map((entry) => (
            <div key={entry.id} className="flex gap-3 animate-fade-in leading-5">
              <span className="text-slate-600 flex-shrink-0">{entry.timestamp}</span>
              <span className={`flex-shrink-0 ${LEVEL_STYLES[entry.level] || 'text-slate-400'}`}>
                {LEVEL_PREFIX[entry.level] || entry.level.toUpperCase()}
              </span>
              <span className="text-slate-300 break-all">{entry.message}</span>
            </div>
          ))
        )}
        <div ref={bottomRef} />
      </div>
    </div>
  )
}
