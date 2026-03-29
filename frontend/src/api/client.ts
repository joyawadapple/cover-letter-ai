import type {
  QuestionnaireResponse,
  SessionCreateResponse,
  SubmitAnswersResponse,
} from '../types'

const BASE = '/api'

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (!res.ok) {
    const body = await res.text()
    throw new Error(`API ${res.status}: ${body}`)
  }
  return res.json()
}

export const api = {
  // Sessions
  createSession(): Promise<SessionCreateResponse> {
    return request('/sessions', { method: 'POST' })
  },

  // Questionnaire
  getQuestionnaire(sessionId: string): Promise<QuestionnaireResponse> {
    return request(`/questionnaire/${sessionId}`)
  },

  submitAnswers(
    sessionId: string,
    phase: 'initial' | 'followup',
    answers: Record<string, string>
  ): Promise<SubmitAnswersResponse> {
    return request(`/questionnaire/${sessionId}/submit`, {
      method: 'POST',
      body: JSON.stringify({ phase, answers }),
    })
  },

  // Pipeline
  runPipeline(sessionId: string, tone: string = 'professional'): Promise<{ status: string }> {
    return request(`/pipeline/${sessionId}/run`, {
      method: 'POST',
      body: JSON.stringify({ tone }),
    })
  },

  regenerate(sessionId: string, tone: string): Promise<{ status: string }> {
    return request(`/pipeline/${sessionId}/regenerate`, {
      method: 'POST',
      body: JSON.stringify({ tone }),
    })
  },
}
