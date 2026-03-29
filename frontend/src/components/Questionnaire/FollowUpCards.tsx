import { useState } from 'react'
import type { FollowUpQuestion } from '../../types'

interface Props {
  questions: FollowUpQuestion[]
  onSubmit: (answers: Record<string, string>) => void
  isLoading: boolean
}

export function FollowUpCards({ questions, onSubmit, isLoading }: Props) {
  const [answers, setAnswers] = useState<Record<string, string>>({})

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    onSubmit(answers)
  }

  return (
    <div className="max-w-2xl mx-auto py-8 px-6 animate-fade-in">
      <div className="mb-8">
        <div className="inline-flex items-center gap-2 px-3 py-1 bg-blue-500/10 rounded-full text-blue-400 text-xs font-medium mb-3">
          <span className="w-1.5 h-1.5 rounded-full bg-blue-400" />
          AI-Generated Follow-ups
        </div>
        <h2 className="text-xl font-semibold text-slate-100">A few more details</h2>
        <p className="text-slate-400 mt-2 text-sm">
          Based on your profile, these questions will help personalise your letter significantly.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-6">
        {questions.map((q, idx) => (
          <div key={q.key} className="animate-slide-in" style={{ animationDelay: `${idx * 80}ms` }}>
            <div className="flex items-start gap-3 mb-2">
              <span className="mt-0.5 text-xs font-mono text-blue-400 bg-blue-500/10 rounded px-1.5 py-0.5">
                Q{idx + 1}
              </span>
              <div>
                <p className="text-sm font-medium text-slate-200">{q.question}</p>
                {q.context && (
                  <p className="text-xs text-slate-500 mt-1 italic">{q.context}</p>
                )}
              </div>
            </div>
            <textarea
              rows={2}
              placeholder="Your answer..."
              value={answers[q.key] || ''}
              onChange={(e) => setAnswers((a) => ({ ...a, [q.key]: e.target.value }))}
              className="w-full bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 text-sm text-slate-100 placeholder-slate-600 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500 resize-none transition-colors"
            />
          </div>
        ))}

        <button
          type="submit"
          disabled={isLoading}
          className="w-full py-2.5 bg-blue-600 hover:bg-blue-500 disabled:bg-slate-700 disabled:text-slate-500 rounded-lg text-sm font-medium text-white transition-colors"
        >
          {isLoading ? 'Saving...' : 'Generate My Cover Letter ✨'}
        </button>
      </form>
    </div>
  )
}
