import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import DashboardView from '../components/DashboardView.vue'

const api = vi.hoisted(() => ({
  listSessions: vi.fn(),
  createSession: vi.fn(),
  getSession: vi.fn(),
  deleteSession: vi.fn(),
  startSession: vi.fn(),
  iterateSession: vi.fn(),
  autoRunSession: vi.fn(),
  stopSession: vi.fn(),
  resetSession: vi.fn(),
  getHistory: vi.fn(),
  restoreSnapshot: vi.fn(),
  createManualTask: vi.fn(),
  addReferenceToken: vi.fn(),
  deleteReferenceToken: vi.fn(),
  updateEngineConfig: vi.fn(),
}))

vi.mock('../api/client', () => ({ api }))

const sessions = [
  {
    session_id: 's1',
    title: 'Session One',
    global_goal: 'Goal one',
    global_status: 'RUNNING',
    iteration: 1,
    created_at: '2026-03-12T00:00:00Z',
    updated_at: '2026-03-12T00:00:00Z',
    current_job: null,
  },
  {
    session_id: 's2',
    title: 'Session Two',
    global_goal: 'Goal two',
    global_status: 'IDLE',
    iteration: 0,
    created_at: '2026-03-12T00:00:00Z',
    updated_at: '2026-03-12T00:00:00Z',
    current_job: null,
  },
]

const stateMap = {
  s1: {
    session_id: 's1',
    title: 'Session One',
    iteration: 1,
    global_status: 'RUNNING',
    global_goal: 'Goal one',
    final_answer: null,
    top_k: 3,
    tokens: {},
    current_job: null,
    created_at: '2026-03-12T00:00:00Z',
    updated_at: '2026-03-12T00:00:00Z',
  },
  s2: {
    session_id: 's2',
    title: 'Session Two',
    iteration: 0,
    global_status: 'IDLE',
    global_goal: 'Goal two',
    final_answer: null,
    top_k: 5,
    tokens: {},
    current_job: null,
    created_at: '2026-03-12T00:00:00Z',
    updated_at: '2026-03-12T00:00:00Z',
  },
}

const historyMap = {
  s1: {
    snapshots: [
      {
        snapshot_id: 'snap-1',
        session_id: 's1',
        iteration: 1,
        global_status: 'RUNNING',
        final_answer: null,
        created_at: '2026-03-12T00:00:00Z',
      },
    ],
  },
  s2: {
    snapshots: [
      {
        snapshot_id: 'snap-2',
        session_id: 's2',
        iteration: 0,
        global_status: 'IDLE',
        final_answer: null,
        created_at: '2026-03-12T00:00:00Z',
      },
    ],
  },
}

describe('DashboardView', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    api.listSessions.mockResolvedValue({ sessions })
    api.getSession.mockImplementation(async (sessionId: 's1' | 's2') => stateMap[sessionId])
    api.getHistory.mockImplementation(async (sessionId: 's1' | 's2') => historyMap[sessionId])
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.clearAllMocks()
  })

  it('loads the initial session and history', async () => {
    const wrapper = mount(DashboardView)
    await flushPromises()

    expect(wrapper.text()).toContain('Session One')
    expect(wrapper.text()).toContain('Iteration 1')
    wrapper.unmount()
  })

  it('switches sessions and loads the selected session state', async () => {
    const wrapper = mount(DashboardView)
    await flushPromises()

    const sessionTwoButton = wrapper.findAll('button').find((button) => button.text().includes('Session Two'))
    expect(sessionTwoButton).toBeTruthy()
    await sessionTwoButton!.trigger('click')
    await flushPromises()

    expect(api.getSession).toHaveBeenCalledWith('s2')
    expect(wrapper.text()).toContain('Goal two')
    wrapper.unmount()
  })
})

