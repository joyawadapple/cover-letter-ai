import type { QualityScores } from '../../types'

interface Props {
  quality: QualityScores
}

function scoreColor(score: number): string {
  if (score >= 8) return 'bg-emerald-500'
  if (score >= 6) return 'bg-yellow-500'
  return 'bg-red-500'
}

function ScoreBar({ label, score, note }: { label: string; score: number; note: string }) {
  const pct = (score / 10) * 100
  return (
    <div className="space-y-1">
      <div className="flex justify-between text-xs">
        <span className="text-slate-400">{label}</span>
        <span className="font-mono text-slate-300">{score.toFixed(1)}/10</span>
      </div>
      <div className="h-1.5 bg-slate-700 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-700 ${scoreColor(score)}`}
          style={{ width: `${pct}%` }}
        />
      </div>
      {note && <p className="text-xs text-slate-500">{note}</p>}
    </div>
  )
}

export function QualityScoresPanel({ quality }: Props) {
  return (
    <div className="mt-6 p-4 bg-slate-800/50 rounded-xl border border-slate-700/50 animate-slide-in">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-sm font-semibold text-slate-300">Quality Assessment</h3>
        <div className={`px-3 py-1 rounded-full text-sm font-bold font-mono ${
          quality.overall >= 8 ? 'bg-emerald-500/20 text-emerald-400' :
          quality.overall >= 6 ? 'bg-yellow-500/20 text-yellow-400' :
          'bg-red-500/20 text-red-400'
        }`}>
          {quality.overall.toFixed(1)} / 10
        </div>
      </div>

      <div className="space-y-4">
        <ScoreBar label="Personalization" score={quality.personalization} note={quality.personalization_note} />
        <ScoreBar label="Relevance" score={quality.relevance} note={quality.relevance_note} />
        <ScoreBar label="Authenticity" score={quality.authenticity} note={quality.authenticity_note} />
      </div>

      {quality.suggestions.length > 0 && (
        <div className="mt-4 pt-4 border-t border-slate-700">
          <p className="text-xs text-slate-400 uppercase tracking-wider mb-2">Suggestions to improve</p>
          <ul className="space-y-1">
            {quality.suggestions.map((s, i) => (
              <li key={i} className="text-xs text-slate-400 flex gap-2">
                <span className="text-blue-400 flex-shrink-0">→</span>
                {s}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
