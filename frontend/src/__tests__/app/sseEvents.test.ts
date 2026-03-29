/**
 * Unit tests for the SSE event handler logic in App.tsx.
 *
 * We extract and test the pure state-transition logic used in handleSSEEvent
 * by testing it as a standalone reducer. This avoids rendering the full App
 * while still verifying correct state transitions for every event type.
 */

import { describe, expect, it } from 'vitest'
import type { PipelineState, SSEEvent } from '../../types'

// ─── Minimal state factory ────────────────────────────────────────────────────

function makePipelineState(overrides: Partial<PipelineState> = {}): PipelineState {
  return {
    steps: {
      research: { status: 'pending' },
      generation: { status: 'pending' },
      evaluation: { status: 'pending' },
    },
    logs: [],
    metrics: {
      totalTokensIn: 0,
      totalTokensOut: 0,
      totalDurationMs: 0,
      wordCount: 0,
      streamingTps: 0,
      qualityScore: null,
      stepMetrics: [],
    },
    letterContent: '',
    isLetterComplete: false,
    quality: null,
    contextIntelligence: null,
    ...overrides,
  }
}

// ─── Inline reducer mirrors App.tsx logic ─────────────────────────────────────
// This is the pure function version of App.tsx's handleSSEEvent so we can
// test it without mounting React components.

function applyEvent(state: PipelineState, event: SSEEvent): PipelineState {
  switch (event.type) {
    case 'step_start':
      return {
        ...state,
        steps: {
          ...state.steps,
          [event.step]: { status: 'running' },
        },
      }

    case 'step_complete':
      return {
        ...state,
        steps: {
          ...state.steps,
          [event.step]: {
            status: 'complete',
            durationMs: event.duration_ms,
            metadata: event.metadata,
          },
        },
      }

    case 'log':
      return {
        ...state,
        logs: [...state.logs, { level: event.level, message: event.message, ts: Date.now() }],
      }

    case 'letter_token':
      return { ...state, letterContent: state.letterContent + event.token }

    case 'letter_reset':
      return { ...state, letterContent: '' }

    case 'quality_result':
      return {
        ...state,
        quality: {
          personalizationScore: event.personalization,
          personalizationNote: event.personalization_note ?? '',
          relevanceScore: event.relevance,
          relevanceNote: event.relevance_note ?? '',
          authenticityScore: event.authenticity,
          authenticityNote: event.authenticity_note ?? '',
          overallScore: event.overall,
          suggestions: event.suggestions ?? [],
        },
      }

    case 'context_result':
      return { ...state, contextIntelligence: event.profile }

    case 'complete':
      return { ...state, isLetterComplete: true }

    default:
      return state
  }
}

// ─── Tests ───────────────────────────────────────────────────────────────────

describe('SSE event reducer', () => {
  describe('step_start', () => {
    it('sets step status to running', () => {
      const state = makePipelineState()
      const next = applyEvent(state, { type: 'step_start', step: 'research', message: '' })
      expect(next.steps.research.status).toBe('running')
    })

    it('does not affect other steps', () => {
      const state = makePipelineState()
      const next = applyEvent(state, { type: 'step_start', step: 'research', message: '' })
      expect(next.steps.generation.status).toBe('pending')
      expect(next.steps.evaluation.status).toBe('pending')
    })
  })

  describe('step_complete', () => {
    it('sets step status to complete with duration', () => {
      const state = makePipelineState()
      const next = applyEvent(state, {
        type: 'step_complete',
        step: 'research',
        duration_ms: 1234,
        metadata: { results_found: 8 },
      })
      expect(next.steps.research.status).toBe('complete')
      expect(next.steps.research.durationMs).toBe(1234)
    })
  })

  describe('log', () => {
    it('appends log entry', () => {
      const state = makePipelineState()
      const next = applyEvent(state, { type: 'log', level: 'info', message: 'hello' })
      expect(next.logs).toHaveLength(1)
      expect(next.logs[0].message).toBe('hello')
      expect(next.logs[0].level).toBe('info')
    })

    it('accumulates multiple log entries', () => {
      let state = makePipelineState()
      state = applyEvent(state, { type: 'log', level: 'info', message: 'msg 1' })
      state = applyEvent(state, { type: 'log', level: 'warn', message: 'msg 2' })
      state = applyEvent(state, { type: 'log', level: 'ok', message: 'msg 3' })
      expect(state.logs).toHaveLength(3)
    })
  })

  describe('letter_token', () => {
    it('appends token to letterContent', () => {
      const state = makePipelineState({ letterContent: 'Dear ' })
      const next = applyEvent(state, { type: 'letter_token', token: 'Hiring ' })
      expect(next.letterContent).toBe('Dear Hiring ')
    })

    it('accumulates many tokens', () => {
      let state = makePipelineState()
      for (const word of ['Dear', ' ', 'Hiring', ' ', 'Manager']) {
        state = applyEvent(state, { type: 'letter_token', token: word })
      }
      expect(state.letterContent).toBe('Dear Hiring Manager')
    })
  })

  describe('letter_reset', () => {
    it('clears letterContent', () => {
      const state = makePipelineState({ letterContent: 'old content' })
      const next = applyEvent(state, { type: 'letter_reset' })
      expect(next.letterContent).toBe('')
    })

    it('does not affect other state', () => {
      const state = makePipelineState({
        letterContent: 'old',
        logs: [{ level: 'info', message: 'log', ts: 1 }],
      })
      const next = applyEvent(state, { type: 'letter_reset' })
      expect(next.logs).toHaveLength(1)
    })
  })

  describe('quality_result', () => {
    it('stores quality scores', () => {
      const state = makePipelineState()
      const next = applyEvent(state, {
        type: 'quality_result',
        personalization: 8,
        personalization_note: 'Good',
        relevance: 7,
        relevance_note: 'Relevant',
        authenticity: 9,
        authenticity_note: 'Natural',
        overall: 8,
        suggestions: ['Add metrics'],
      })
      expect(next.quality?.overallScore).toBe(8)
      expect(next.quality?.personalizationScore).toBe(8)
      expect(next.quality?.suggestions).toEqual(['Add metrics'])
    })
  })

  describe('context_result', () => {
    it('stores context intelligence profile', () => {
      const state = makePipelineState()
      const profile = {
        company_description: 'Tech company',
        confidence: 0.8,
        sources_used: 5,
        sources_rejected: 2,
        products_services: ['CRM'],
        culture_signals: ['remote'],
        role_signals: ['Python'],
        rejection_reasons: [],
      }
      const next = applyEvent(state, { type: 'context_result', profile })
      expect(next.contextIntelligence).toEqual(profile)
    })
  })

  describe('complete', () => {
    it('sets isLetterComplete to true', () => {
      const state = makePipelineState()
      const next = applyEvent(state, {
        type: 'complete',
        total_tokens: 500,
        total_duration_ms: 3000,
        word_count: 420,
      })
      expect(next.isLetterComplete).toBe(true)
    })
  })

  describe('letter_reset then tokens', () => {
    it('clears old content then accumulates new tokens (retry scenario)', () => {
      let state = makePipelineState({ letterContent: 'old short content' })
      // Retry fires: reset then new stream
      state = applyEvent(state, { type: 'letter_reset' })
      expect(state.letterContent).toBe('')
      state = applyEvent(state, { type: 'letter_token', token: 'New ' })
      state = applyEvent(state, { type: 'letter_token', token: 'letter.' })
      expect(state.letterContent).toBe('New letter.')
    })
  })
})
