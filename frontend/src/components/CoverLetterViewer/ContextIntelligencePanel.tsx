import type { ContextIntelligence } from '../../types'

interface Props {
  context: ContextIntelligence
}

function confidenceLabel(c: number): { text: string; color: string } {
  if (c >= 0.65) return { text: 'High', color: 'text-emerald-400' }
  if (c >= 0.4) return { text: 'Moderate', color: 'text-yellow-400' }
  return { text: 'Low', color: 'text-red-400' }
}

function TagList({ items, color }: { items: string[]; color: string }) {
  if (!items.length) return <span className="text-xs text-slate-600 italic">none found</span>
  return (
    <div className="flex flex-wrap gap-1 mt-1">
      {items.map((item, i) => (
        <span key={i} className={`text-xs px-2 py-0.5 rounded-full ${color}`}>
          {item}
        </span>
      ))}
    </div>
  )
}

export function ContextIntelligencePanel({ context }: Props) {
  const conf = confidenceLabel(context.confidence)

  return (
    <div className="mt-4 p-4 bg-slate-800/50 rounded-xl border border-slate-700/50 animate-slide-in">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-sm font-semibold text-slate-300">Research Context</h3>
        <div className="flex items-center gap-2 text-xs text-slate-500">
          <span>{context.sources_used} used</span>
          <span>/</span>
          <span>{context.sources_rejected} rejected</span>
          <span className={`ml-1 font-semibold ${conf.color}`}>
            {conf.text} confidence ({Math.round(context.confidence * 100)}%)
          </span>
        </div>
      </div>

      <div className="space-y-3">
        {context.company_description && (
          <div>
            <p className="text-xs text-slate-400 uppercase tracking-wider mb-1">Summary</p>
            <p className="text-xs text-slate-300 leading-relaxed">{context.company_description}</p>
          </div>
        )}

        {context.industry && (
          <div>
            <p className="text-xs text-slate-400 uppercase tracking-wider">Industry</p>
            <p className="text-xs text-slate-300 mt-0.5">{context.industry}</p>
          </div>
        )}

        <div>
          <p className="text-xs text-slate-400 uppercase tracking-wider">Products / Services</p>
          <TagList items={context.products_services} color="bg-blue-900/50 text-blue-300" />
        </div>

        <div>
          <p className="text-xs text-slate-400 uppercase tracking-wider">Culture signals</p>
          <TagList items={context.culture_signals} color="bg-violet-900/50 text-violet-300" />
        </div>

        <div>
          <p className="text-xs text-slate-400 uppercase tracking-wider">Role signals</p>
          <TagList items={context.role_signals} color="bg-emerald-900/50 text-emerald-300" />
        </div>

        {context.rejection_reasons.length > 0 && (
          <div className="pt-2 border-t border-slate-700">
            <p className="text-xs text-slate-400 uppercase tracking-wider mb-1">Filtered out</p>
            <ul className="space-y-0.5">
              {context.rejection_reasons.map((r, i) => (
                <li key={i} className="text-xs text-slate-500 flex gap-2">
                  <span className="text-slate-600 flex-shrink-0">×</span>
                  {r}
                </li>
              ))}
            </ul>
          </div>
        )}

        {context.confidence < 0.4 && (
          <div className="pt-2 border-t border-slate-700">
            <p className="text-xs text-yellow-500/80">
              Low confidence — the letter was written without strong company context. Adding the company URL improves results.
            </p>
          </div>
        )}
      </div>
    </div>
  )
}
