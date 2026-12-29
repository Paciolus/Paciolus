/**
 * Sprint 1140 — the home page's background video.
 *
 * The still is always there; the video is added only after the page has loaded,
 * on wide screens, for visitors who have not asked for less motion or less data;
 * whenever it can move, it can be paused (WCAG 2.2.2).
 */
import React from 'react'
import { existsSync } from 'fs'
import { join } from 'path'
import { DotGridHero, HeroVideo } from '@/components/marketing/stage'
import { act, fireEvent, render, screen } from '@/test-utils'

const originalMatchMedia = window.matchMedia
let listeners: Array<() => void> = []
let query = { matches: true }

function setup({ matches = true, readyState = 'complete', saveData }: { matches?: boolean; readyState?: string; saveData?: boolean } = {}) {
  query = { matches }
  listeners = []
  window.matchMedia = jest.fn().mockImplementation((media: string) => ({
    media,
    get matches() {
      return query.matches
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
}

afterEach(() => {
  window.matchMedia = originalMatchMedia
  delete (document as unknown as Record<string, unknown>).readyState
  delete (navigator as unknown as Record<string, unknown>).connection
  jest.restoreAllMocks()
})

const video = (c: HTMLElement) => c.querySelector('video')

describe('HeroVideo', () => {
  it('plays a silent looping video behind the still, hidden from assistive technology', () => {
    setup()
    const { container } = render(<HeroVideo />)
    expect(container.querySelector('.ps-hero-video')).toHaveAttribute('aria-hidden', 'true')
    expect(container.querySelector('img')).toHaveAttribute('alt', '')
    expect(video(container)).toHaveProperty('muted', true)
    expect(video(container)).toHaveAttribute('loop')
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

  it('asks for a wide screen and no reduced-motion preference', () => {
    setup({ matches: false })
    const { container } = render(<HeroVideo />)
    expect(window.matchMedia).toHaveBeenCalledWith('(min-width: 768px) and (prefers-reduced-motion: no-preference)')
    expect(video(container)).toBeNull()
    expect(screen.queryByRole('button')).toBeNull()
  })

  it('shows only the still when the visitor saves data', () => {
    setup({ saveData: true })
    const { container } = render(<HeroVideo />)
    expect(video(container)).toBeNull()
  })

  it('removes the video when the preference changes while the page is open', () => {
    setup()
    const { container } = render(<HeroVideo />)
    expect(video(container)).not.toBeNull()
    query.matches = false
    act(() => listeners.forEach((l) => l()))
    expect(video(container)).toBeNull()
  })

  it('can be paused and played again', () => {
    setup()
    const { container } = render(<HeroVideo />)
    const v = video(container)!
    let paused = false
    Object.defineProperty(v, 'paused', { get: () => paused })
    v.pause = jest.fn(() => {
      paused = true
      fireEvent.pause(v)
    })
    v.play = jest.fn(async () => {
      paused = false
      fireEvent.play(v)
    })
    fireEvent.play(v)
    fireEvent.click(screen.getByRole('button', { name: 'Pause background video' }))
    expect(v.pause).toHaveBeenCalledTimes(1)
    fireEvent.click(screen.getByRole('button', { name: 'Play background video' }))
    expect(v.play).toHaveBeenCalledTimes(1)
    expect(screen.getByRole('button', { name: 'Pause background video' })).toBeInTheDocument()
  })

  it('points at files that exist', () => {
    setup()
    const { container } = render(<HeroVideo />)
    const urls = [
      container.querySelector('img')!.getAttribute('src')!,
      ...[...container.querySelectorAll('source')].map((s) => s.getAttribute('srcset') ?? s.getAttribute('src')!),
    ]
    expect(urls).toHaveLength(4)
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
