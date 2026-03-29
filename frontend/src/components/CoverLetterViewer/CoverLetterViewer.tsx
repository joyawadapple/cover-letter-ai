import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import type { ContextIntelligence, QualityScores } from '../../types'
import { QualityScoresPanel } from './QualityScores'
import { ContextIntelligencePanel } from './ContextIntelligencePanel'

interface Props {
  content: string
  isStreaming: boolean
  isComplete: boolean
  quality: QualityScores | null
  contextIntelligence: ContextIntelligence | null
  tone: string
  onToneChange: (tone: string) => void
  onRegenerate: () => void
}

const TONES = ['professional', 'confident', 'conversational'] as const

function copyToClipboard(text: string) {
  navigator.clipboard.writeText(text)
}

function downloadMarkdown(text: string) {
  const blob = new Blob([text], { type: 'text/markdown' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = 'cover-letter.md'
  a.click()
  URL.revokeObjectURL(url)
}

export function CoverLetterViewer({
  content,
  isStreaming,
  isComplete,
  quality,
  contextIntelligence,
  tone,
  onToneChange,
  onRegenerate,
}: Props) {
  return (
    <div className="flex flex-col h-full overflow-y-auto scrollbar-thin p-6">
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-sm font-semibold text-slate-300">Cover Letter</h2>
        {isComplete && (
          <div className="flex items-center gap-2">
            <button
              onClick={() => copyToClipboard(content)}
              className="px-3 py-1 text-xs bg-slate-700 hover:bg-slate-600 rounded-lg text-slate-300 transition-colors"
            >
              Copy
            </button>
            <button
              onClick={() => downloadMarkdown(content)}
              className="px-3 py-1 text-xs bg-slate-700 hover:bg-slate-600 rounded-lg text-slate-300 transition-colors"
            >
              Download .md
            </button>
          </div>
        )}
      </div>

      {/* Letter content */}
      <div className="flex-1 prose prose-invert prose-sm max-w-none">
        <div className="text-slate-200 leading-relaxed">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>
            {content}
          </ReactMarkdown>
          {isStreaming && (
            <span className="inline-block w-0.5 h-4 bg-blue-400 animate-pulse ml-0.5 align-text-bottom" />
          )}
        </div>
      </div>

      {/* Quality scores */}
      {quality && <QualityScoresPanel quality={quality} />}

      {/* Research context */}
      {contextIntelligence && <ContextIntelligencePanel context={contextIntelligence} />}

      {/* Regenerate controls */}
      {isComplete && (
        <div className="mt-6 pt-4 border-t border-slate-800 flex items-center gap-3">
          <span className="text-xs text-slate-500">Regenerate with tone:</span>
          <div className="flex gap-2">
            {TONES.map((t) => (
              <button
                key={t}
                onClick={() => onToneChange(t)}
                className={`px-3 py-1 text-xs rounded-lg capitalize transition-colors ${
                  tone === t
                    ? 'bg-blue-600 text-white'
                    : 'bg-slate-700 text-slate-400 hover:bg-slate-600'
                }`}
              >
                {t}
              </button>
            ))}
          </div>
          <button
            onClick={onRegenerate}
            className="ml-auto px-4 py-1.5 text-xs bg-blue-600 hover:bg-blue-500 rounded-lg text-white font-medium transition-colors"
          >
            ↺ Regenerate
          </button>
        </div>
      )}
    </div>
  )
}
