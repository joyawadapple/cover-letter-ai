import { useState } from 'react'
import type { Question } from '../../types'

interface Props {
  questions: Question[]
  onSubmit: (answers: Record<string, string>) => void
  isLoading: boolean
  title?: string
  subtitle?: string
}

export function QuestionnaireForm({ questions, onSubmit, isLoading, title, subtitle }: Props) {
  const [answers, setAnswers] = useState<Record<string, string>>({})
  const [errors, setErrors] = useState<Record<string, string>>({})

  function validate(): boolean {
    const newErrors: Record<string, string> = {}
    for (const q of questions) {
      if (q.required && !answers[q.key]?.trim()) {
        newErrors[q.key] = 'This field is required'
      }
      if (q.input_type === 'number' && answers[q.key] !== undefined) {
        const val = Number(answers[q.key])
        if (isNaN(val) || val < 0) {
          newErrors[q.key] = 'Must be 0 or greater'
        }
      }
    }
    setErrors(newErrors)
    return Object.keys(newErrors).length === 0
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (validate()) {
      onSubmit(answers)
    }
  }

  return (
    <div className="max-w-2xl mx-auto py-8 px-6 animate-fade-in">
      {title && (
        <div className="mb-8">
          <h1 className="text-2xl font-semibold text-slate-100">{title}</h1>
          {subtitle && <p className="text-slate-400 mt-2 text-sm">{subtitle}</p>}
        </div>
      )}
      <form onSubmit={handleSubmit} className="space-y-5">
        {questions.map((q) => (
          <div key={q.key}>
            <label className="block text-sm font-medium text-slate-300 mb-1.5">
              {q.label}
              {!q.required && <span className="text-slate-600 ml-1">(optional)</span>}
            </label>
            {q.input_type === 'textarea' ? (
              <textarea
                rows={3}
                placeholder={q.placeholder}
                value={answers[q.key] || ''}
                onChange={(e) => setAnswers((a) => ({ ...a, [q.key]: e.target.value }))}
                className={`w-full bg-slate-800 border rounded-lg px-3 py-2 text-sm text-slate-100 placeholder-slate-600 focus:outline-none focus:ring-2 focus:ring-blue-500 resize-none transition-colors ${
                  errors[q.key] ? 'border-red-500' : 'border-slate-700 focus:border-blue-500'
                }`}
              />
            ) : (
              <input
                type={q.input_type}
                placeholder={q.placeholder}
                min={q.input_type === 'number' ? 0 : undefined}
                value={answers[q.key] || ''}
                onChange={(e) => setAnswers((a) => ({ ...a, [q.key]: e.target.value }))}
                className={`w-full bg-slate-800 border rounded-lg px-3 py-2 text-sm text-slate-100 placeholder-slate-600 focus:outline-none focus:ring-2 focus:ring-blue-500 transition-colors ${
                  errors[q.key] ? 'border-red-500' : 'border-slate-700 focus:border-blue-500'
                }`}
              />
            )}
            {errors[q.key] && (
              <p className="text-xs text-red-400 mt-1">{errors[q.key]}</p>
            )}
          </div>
        ))}
        <button
          type="submit"
          disabled={isLoading}
          className="w-full py-2.5 bg-blue-600 hover:bg-blue-500 disabled:bg-slate-700 disabled:text-slate-500 rounded-lg text-sm font-medium text-white transition-colors"
        >
          {isLoading ? 'Processing...' : 'Continue →'}
        </button>
      </form>
    </div>
  )
}
