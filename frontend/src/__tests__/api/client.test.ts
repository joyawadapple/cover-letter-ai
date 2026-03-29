/**
 * Unit tests for api/client.ts
 *
 * fetch is globally available in jsdom. We replace it with vi.fn() so
 * tests run without a network and control exactly what the server "returns".
 */

import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../../api/client'

function mockFetch(data: unknown, status = 200) {
  return vi.fn().mockResolvedValue({
    ok: status >= 200 && status < 300,
    status,
    json: () => Promise.resolve(data),
    text: () => Promise.resolve(JSON.stringify(data)),
  })
}

beforeEach(() => {
  vi.restoreAllMocks()
})

// ─── createSession ──────────────────────────────────────────────────────────

describe('api.createSession', () => {
  it('POSTs to /api/sessions', async () => {
    global.fetch = mockFetch({ session_id: 'abc-123' })
    await api.createSession()
    expect(fetch).toHaveBeenCalledWith('/api/sessions', expect.objectContaining({ method: 'POST' }))
  })

  it('returns session_id from response', async () => {
    global.fetch = mockFetch({ session_id: 'my-session' })
    const result = await api.createSession()
    expect(result.session_id).toBe('my-session')
  })

  it('throws on non-ok response', async () => {
    global.fetch = mockFetch({ detail: 'Server error' }, 500)
    await expect(api.createSession()).rejects.toThrow('API 500')
  })
})

// ─── getQuestionnaire ───────────────────────────────────────────────────────

describe('api.getQuestionnaire', () => {
  it('GETs /api/questionnaire/{sessionId}', async () => {
    global.fetch = mockFetch({ phase: 'initial', questions: [] })
    await api.getQuestionnaire('sess-1')
    expect(fetch).toHaveBeenCalledWith(
      '/api/questionnaire/sess-1',
      expect.objectContaining({ headers: expect.objectContaining({ 'Content-Type': 'application/json' }) })
    )
  })

  it('returns phase and questions', async () => {
    global.fetch = mockFetch({
      phase: 'initial',
      questions: [{ key: 'name', label: 'Full Name', placeholder: '', required: true, input_type: 'text' }],
    })
    const result = await api.getQuestionnaire('sess-1')
    expect(result.phase).toBe('initial')
    expect(result.questions).toHaveLength(1)
  })

  it('throws on 404', async () => {
    global.fetch = mockFetch({ detail: 'Session not found' }, 404)
    await expect(api.getQuestionnaire('bad-id')).rejects.toThrow('API 404')
  })
})

// ─── submitAnswers ──────────────────────────────────────────────────────────

describe('api.submitAnswers', () => {
  it('POSTs with phase and answers', async () => {
    global.fetch = mockFetch({ phase: 'followup', followup_questions: [], message: '' })
    await api.submitAnswers('sess-1', 'initial', { company_name: 'Acme' })
    expect(fetch).toHaveBeenCalledWith(
      '/api/questionnaire/sess-1/submit',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ phase: 'initial', answers: { company_name: 'Acme' } }),
      })
    )
  })

  it('returns followup phase response', async () => {
    global.fetch = mockFetch({
      phase: 'followup',
      followup_questions: [{ key: 'q1', question: 'Why?', context: '' }],
      message: 'Answer follow-ups',
    })
    const result = await api.submitAnswers('sess-1', 'initial', {})
    expect(result.phase).toBe('followup')
    expect(result.followup_questions).toHaveLength(1)
  })

  it('throws on 422 validation error', async () => {
    global.fetch = mockFetch({ detail: 'Required fields missing' }, 422)
    await expect(api.submitAnswers('s', 'initial', {})).rejects.toThrow('API 422')
  })
})

// ─── runPipeline ─────────────────────────────────────────────────────────────

describe('api.runPipeline', () => {
  it('POSTs to /api/pipeline/{sessionId}/run', async () => {
    global.fetch = mockFetch({ status: 'started', session_id: 's1' })
    await api.runPipeline('s1', 'professional')
    expect(fetch).toHaveBeenCalledWith(
      '/api/pipeline/s1/run',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ tone: 'professional' }),
      })
    )
  })

  it('uses professional as default tone', async () => {
    global.fetch = mockFetch({ status: 'started' })
    await api.runPipeline('s1')
    const call = (fetch as ReturnType<typeof vi.fn>).mock.calls[0]
    const body = JSON.parse(call[1].body)
    expect(body.tone).toBe('professional')
  })

  it('throws on 400 questionnaire-not-complete', async () => {
    global.fetch = mockFetch({ detail: 'Questionnaire not complete' }, 400)
    await expect(api.runPipeline('s1')).rejects.toThrow('API 400')
  })
})

// ─── regenerate ──────────────────────────────────────────────────────────────

describe('api.regenerate', () => {
  it('POSTs to /api/pipeline/{sessionId}/regenerate', async () => {
    global.fetch = mockFetch({ status: 'started' })
    await api.regenerate('s1', 'confident')
    expect(fetch).toHaveBeenCalledWith(
      '/api/pipeline/s1/regenerate',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ tone: 'confident' }),
      })
    )
  })
})
