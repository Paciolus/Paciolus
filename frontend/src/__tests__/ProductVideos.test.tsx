/**
 * The overview video on the demo page and the walkthrough in each tool's header: every tool has one,
 * the files exist, nothing downloads before a click, and the dialog can be used from the keyboard.
 */
import { existsSync, statSync } from 'fs'
import path from 'path'
import userEvent from '@testing-library/user-event'
import { OverviewVideo } from '@/components/marketing/stage'
import { ToolMasthead } from '@/components/toolGuide'
import { TOOL_LEDGER } from '@/content/tool-ledger'
import { TOOL_WALKTHROUGHS } from '@/content/tool-walkthroughs'
import { render, screen, within } from '@/test-utils'

const publicFile = (file: string) => path.join(process.cwd(), 'public', file)
const play = jest.fn(() => Promise.resolve())

beforeEach(() => {
  play.mockClear()
  Object.defineProperty(HTMLMediaElement.prototype, 'play', { configurable: true, value: play })
})

describe('tool walkthroughs', () => {
  it('covers exactly the tools in the ledger', () => {
    expect(Object.keys(TOOL_WALKTHROUGHS).sort()).toEqual(TOOL_LEDGER.map(t => t.id).sort())
  })

  it.each(Object.entries(TOOL_WALKTHROUGHS))('%s has a video of a sensible size and a still', (_id, { file, steps }) => {
    expect(statSync(publicFile(`${file}.mp4`)).size).toBeLessThan(6_000_000)
    expect(existsSync(publicFile(`${file}.webp`))).toBe(true)
    expect(steps.length).toBeGreaterThan(1)
  })

  it('opens from the header, plays, and gives focus back when Escape closes it', async () => {
    const user = userEvent.setup()
    const { container } = render(<ToolMasthead toolKey="ap_testing" title="AP Payment Testing" />)
    expect(container.querySelector('video')).toBeNull()

    const button = screen.getByRole('button', { name: /^Watch the AP Payment Testing walkthrough \(\d+ seconds\)$/ })
    await user.click(button)
    const dialog = screen.getByRole('dialog', { name: 'AP Payment Testing walkthrough' })
    const video = dialog.querySelector('video')!
    expect(video).toHaveAttribute('controls')
    expect(video).toHaveAttribute('src', '/marketing/video/ap-testing-v1.mp4')
    expect(within(dialog).getAllByRole('listitem').length).toBe(TOOL_WALKTHROUGHS.ap_testing!.steps.length)

    await user.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(button).toHaveFocus()
  })

  it('shows no button for a page that is not one of the tools', () => {
    render(<ToolMasthead toolKey="composite_risk" title="Composite Risk" />)
    expect(screen.queryByRole('button', { name: /walkthrough/ })).not.toBeInTheDocument()
  })
})

describe('overview video', () => {
  it('downloads and plays nothing until the visitor presses play', async () => {
    const user = userEvent.setup()
    const { container } = render(<OverviewVideo />)
    const video = container.querySelector('video')!
    expect(video).toHaveAttribute('preload', 'none')
    expect(video).not.toHaveAttribute('autoplay')
    expect(play).not.toHaveBeenCalled()

    await user.click(screen.getByRole('button', { name: /Play the overview video/ }))
    expect(play).toHaveBeenCalledTimes(1)
    expect(video).toHaveAttribute('controls')
    expect(screen.queryByRole('button', { name: /Play the overview video/ })).not.toBeInTheDocument()
  })

  it('has its files and a text version', () => {
    const { container } = render(<OverviewVideo />)
    const video = container.querySelector('video')!
    expect(existsSync(publicFile(video.getAttribute('src')!))).toBe(true)
    expect(existsSync(publicFile(video.getAttribute('poster')!))).toBe(true)
    expect(screen.getByText('Read what the video shows')).toBeInTheDocument()
  })
})
