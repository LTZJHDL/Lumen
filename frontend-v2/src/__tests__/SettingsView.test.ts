import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import SettingsView from '../components/SettingsView.vue'

const api = vi.hoisted(() => ({
  getConfig: vi.fn(),
  updateConfig: vi.fn(),
  listPrompts: vi.fn(),
  getPrompt: vi.fn(),
  updatePrompt: vi.fn(),
}))

vi.mock('../api/client', () => ({ api }))

describe('SettingsView', () => {
  beforeEach(() => {
    api.getConfig.mockResolvedValue({
      OPENAI_API_KEY: 'sk-stored***',
      OPENAI_BASE_URL: 'https://api.example.com/v1',
      DEFAULT_MODEL: 'gpt-5',
      GLOBAL_RPM_LIMIT: 120,
      SUBAGENT_CONFIGS: {
        cls_init: {
          api_key: 'sk-agent***',
          model: 'old-model',
          base_url: 'https://api.example.com/v1',
        },
      },
    })
    api.updateConfig.mockResolvedValue({ status: 'success' })
    api.listPrompts.mockResolvedValue([])
    api.getPrompt.mockResolvedValue({ name: 'prompt', content: '' })
    api.updatePrompt.mockResolvedValue({ status: 'success' })
  })

  it('keeps masked keys out of password inputs and only submits changed fields', async () => {
    const wrapper = mount(SettingsView)
    await flushPromises()

    const passwordInputs = wrapper.findAll('input[type="password"]')
    const globalPasswordInput = passwordInputs[0]!
    expect((globalPasswordInput.element as HTMLInputElement).value).toBe('')
    expect(wrapper.text()).toContain('Stored key: sk-stored***')
    expect(wrapper.text()).toContain('Current limit: 120 requests/minute.')

    const overrideModelInput = wrapper.findAll('input[placeholder="Override Model"]')[0]!
    await overrideModelInput.setValue('new-model')

    const rpmInput = wrapper.find('input[placeholder="Blank means unlimited"]')
    await rpmInput.setValue('60')

    const saveButton = wrapper.findAll('button').find((button) => button.text().includes('Save'))
    expect(saveButton).toBeTruthy()
    await saveButton!.trigger('click')
    await flushPromises()

    const payload = api.updateConfig.mock.calls[0]![0]
    expect(payload).not.toHaveProperty('openai_api_key')
    expect(payload.global_rpm_limit).toBe(60)
    expect(payload.subagent_configs).toEqual({
      cls_init: {
        model: 'new-model',
      },
    })
  })
})
