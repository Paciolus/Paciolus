/**
 * The home page's background video.
 *
 * The still is always there; the video is added only after the page has loaded,
 * for visitors who have not asked for less motion or less data; it shows only
 * once it plays, and whenever it can move, it can be paused (WCAG 2.2.2).
 * Visitors who ask for less motion can start it themselves.
 */
import React from 'react'
import { existsSync } from 'fs'
import { join } from 'path'
import { DotGridHero, HeroVideo } from '@/components/marketing/stage'
import { act, fireEvent, render, screen } from '@/test-utils'

const originalMatchMedia = window.matchMedia
let listeners: Array<() => void> = []
let state = { motion: true, phone: false }
let refuse = false
let play: jest.SpyInstance

function setup({ motion = true, phone = false, readyState = 'complete', saveData, refused = false }: { motion?: boolean; phone?: boolean; readyState?: string; saveData?: boolean; refused?: boolean } = {}) {
  state = { motion, phone }
  refuse = refused
  listeners = []
  window.matchMedia = jest.fn().mockImplementation((media: string) => ({
    media,
    get matches() {
      return media.includes('max-width') ? state.phone : state.motion
    },
    addEventListener: (_: string, fn: () => void) => listeners.push(fn),
    removeEventListener: (_: string, fn: () => void) => {
      listeners = listeners.filter((l) => l !== fn)
    },
    addListener: jest.fn(),
    removeListener: jest.fn(),
  }))
  Object.defineProperty(document, 'readyState', { configurable: true, get: () => readyState })
  Object.defineProperty(navigator, 'connection', { configurable: true, value: { saveData } })
  const paused = new WeakMap<HTMLMediaElement, boolean>()
  jest.spyOn(HTMLMediaElement.prototype, 'paused', 'get').mockImplementation(function (this: HTMLMediaElement) {
    return paused.get(this) ?? true
  })
  play = jest.spyOn(HTMLMediaElement.prototype, 'play').mockImplementation(async function (this: HTMLMediaElement) {
    if (refuse) throw new DOMException('refused', 'NotAllowedError')
    paused.set(this, false)
    await Promise.resolve()
    act(() => {
      fireEvent.playing(this)
    })
  })
  jest.spyOn(HTMLMediaElement.prototype, 'pause').mockImplementation(function (this: HTMLMediaElement) {
    paused.set(this, true)
    fireEvent.pause(this)
  })
}

afterEach(() => {
  window.matchMedia = originalMatchMedia
  delete (document as unknown as Record<string, unknown>).readyState
  delete (navigator as unknown as Record<string, unknown>).connection
  jest.restoreAllMocks()
})

const video = (c: HTMLElement) => c.querySelector('video')
const settle = () => act(async () => undefined)

describe('HeroVideo', () => {
  it('plays a silent looping video behind the still, hidden from assistive technology', async () => {
    setup()
    const { container } = render(<HeroVideo />)
    await settle()
    expect(container.querySelector('.ps-hero-video')).toHaveAttribute('aria-hidden', 'true')
    expect(container.querySelector('img')).toHaveAttribute('alt', '')
    expect(video(container)).toHaveProperty('muted', true)
    expect(video(container)).toHaveAttribute('muted')
    expect(video(container)).toHaveAttribute('loop')
    expect(play).toHaveBeenCalledTimes(1)
    expect(video(container)).toHaveAttribute('data-started')
  })

  it('waits for the page to load', () => {
    setup({ readyState: 'interactive' })
    const { container } = render(<HeroVideo />)
    expect(container.querySelector('img')).not.toBeNull()
    expect(video(container)).toBeNull()
    act(() => {
      window.dispatchEvent(new Event('load'))
    })
    expect(video(container)).not.toBeNull()
  })

  it('plays the phone framing on a phone and changes when the phone is turned', async () => {
    setup({ phone: true })
    const { container } = render(<HeroVideo />)
    expect(video(container)!.getAttribute('src')).toMatch(/-phone\.mp4$/)
    state.phone = false
    act(() => listeners.forEach((l) => l()))
    expect(video(container)!.getAttribute('src')).toMatch(/window-light-v1\.mp4$/)
    expect(play).toHaveBeenCalledTimes(2)
    await settle()
    expect(screen.getByRole('button', { name: 'Pause background video' })).toBeInTheDocument()
  })

  it('keeps the still, without a button, when the browser refuses to start, and tries again on a tap', async () => {
    setup({ refused: true })
    const { container } = render(<HeroVideo />)
    await settle()
    expect(video(container)).not.toHaveAttribute('data-started')
    expect(screen.queryByRole('button')).toBeNull()
    refuse = false
    await act(async () => {
      fireEvent.touchEnd(document.body)
    })
    expect(video(container)).toHaveAttribute('data-started')
    expect(screen.getByRole('button', { name: 'Pause background video' })).toBeInTheDocument()
  })

  it('shows the still and a play button when the visitor asks for less motion, and starts only on that button', async () => {
    setup({ motion: false })
    const { container } = render(<HeroVideo />)
    await settle()
    expect(video(container)).toBeNull()
    fireEvent.click(document.body)
    expect(video(container)).toBeNull()
    expect(play).not.toHaveBeenCalled()

    fireEvent.click(screen.getByRole('button', { name: 'Play background video' }))
    await settle()
    expect(video(container)).toHaveAttribute('data-started')
    fireEvent.click(screen.getByRole('button', { name: 'Pause background video' }))
    expect(video(container)!.paused).toBe(true)
    fireEvent.click(document.body)
    expect(video(container)!.paused).toBe(true)
  })

  it('keeps the play button when a requested start is refused', async () => {
    setup({ motion: false, refused: true })
    const { container } = render(<HeroVideo />)
    fireEvent.click(screen.getByRole('button', { name: 'Play background video' }))
    await settle()
    expect(video(container)).not.toHaveAttribute('data-started')
    refuse = false
    fireEvent.click(screen.getByRole('button', { name: 'Play background video' }))
    await settle()
    expect(video(container)).toHaveAttribute('data-started')
  })

  it('shows only the still when the visitor saves data', () => {
    setup({ saveData: true })
    const { container } = render(<HeroVideo />)
    expect(video(container)).toBeNull()
    expect(screen.queryByRole('button')).toBeNull()
  })

  it('removes the video when the preference changes while the page is open', () => {
    setup()
    const { container } = render(<HeroVideo />)
    expect(video(container)).not.toBeNull()
    state.motion = false
    act(() => listeners.forEach((l) => l()))
    expect(video(container)).toBeNull()
    expect(screen.getByRole('button', { name: 'Play background video' })).toBeInTheDocument()
  })

  it('stays paused when the visitor pauses it, until they play it again', async () => {
    setup()
    const { container } = render(<HeroVideo />)
    await settle()
    const v = video(container)!
    fireEvent.click(screen.getByRole('button', { name: 'Pause background video' }))
    expect(v.paused).toBe(true)
    fireEvent.click(document.body)
    expect(v.paused).toBe(true)
    fireEvent.click(screen.getByRole('button', { name: 'Play background video' }))
    await settle()
    expect(v.paused).toBe(false)
    expect(screen.getByRole('button', { name: 'Pause background video' })).toBeInTheDocument()
  })

  it('stays paused when the phone is turned, and keeps the play button', async () => {
    setup()
    const { container } = render(<HeroVideo />)
    await settle()
    fireEvent.click(screen.getByRole('button', { name: 'Pause background video' }))
    state.phone = true
    act(() => listeners.forEach((l) => l()))
    await settle()
    expect(video(container)!.paused).toBe(true)
    expect(video(container)).not.toHaveAttribute('autoplay')
    fireEvent.click(screen.getByRole('button', { name: 'Play background video' }))
    await settle()
    expect(video(container)!.paused).toBe(false)
  })

  it('does not count an earlier start for a video added again', async () => {
    setup()
    const { container } = render(<HeroVideo />)
    await settle()
    state.motion = false
    act(() => listeners.forEach((l) => l()))
    refuse = true
    state.motion = true
    act(() => listeners.forEach((l) => l()))
    await settle()
    expect(video(container)).not.toBeNull()
    expect(video(container)).not.toHaveAttribute('data-started')
    expect(screen.queryByRole('button')).toBeNull()
  })

  it('points at files that exist', () => {
    const urls = [false, true].flatMap((phone) => {
      setup({ phone })
      const { container, unmount } = render(<HeroVideo />)
      const found = [
        container.querySelector('img')!.getAttribute('src')!,
        container.querySelector('source')!.getAttribute('srcset')!,
        video(container)!.getAttribute('src')!,
      ]
      unmount()
      return found
    })
    expect(new Set(urls).size).toBe(4)
    urls.forEach((u) => expect(existsSync(join(process.cwd(), 'public', u))).toBe(true))
  })
})

describe('DotGridHero backdrop', () => {
  it('replaces the grid, lines and glow only where a backdrop is given', () => {
    const plain = render(<DotGridHero>x</DotGridHero>)
    expect(plain.container.querySelectorAll('.ps-hero-grid, .ps-hero-lines, .ps-glow')).toHaveLength(3)
    const withBackdrop = render(<DotGridHero backdrop={<i data-testid="b" />}>x</DotGridHero>)
    expect(withBackdrop.container.querySelectorAll('.ps-hero-grid, .ps-hero-lines, .ps-glow')).toHaveLength(0)
    expect(screen.getByTestId('b')).toBeInTheDocument()
  })
})
