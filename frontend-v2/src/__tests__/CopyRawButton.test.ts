import { mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import CopyRawButton from '../components/CopyRawButton.vue'

describe('CopyRawButton', () => {
  beforeEach(() => {
    Object.assign(navigator, {
      clipboard: {
        writeText: vi.fn().mockResolvedValue(undefined),
      },
    })
  })

  it('copies the raw content string', async () => {
    const wrapper = mount(CopyRawButton, {
      props: { content: '## Raw Markdown\n\n- item' },
    })

    await wrapper.get('button').trigger('click')

    expect(navigator.clipboard.writeText).toHaveBeenCalledWith('## Raw Markdown\n\n- item')
    expect(wrapper.text()).toContain('Copied')
  })
})
