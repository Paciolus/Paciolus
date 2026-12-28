/**
 * GlobalCommandPalette telemetry tests (Sprint 1035, pre-launch order 34, 34C).
 *
 * Owner decision 2026-12-23: analytics beacons never carry text a user typed.
 * palette_select and palette_empty_search send the search length, not the search.
 */
import { GlobalCommandPalette } from '@/components/shared/CommandPalette/GlobalCommandPalette'
import type { PaletteCommand } from '@/types/commandPalette'
import { trackEvent } from '@/utils/telemetry'
import { fireEvent, render, screen } from '@/test-utils'

jest.mock('framer-motion', () => ({
  motion: {
    div: ({ initial, animate, exit, transition, variants, children, ...rest }: any) => (
      <div {...rest}>{children}</div>
    ),
  },
  AnimatePresence: ({ children }: any) => <>{children}</>,
}))

jest.mock('next/navigation', () => ({
  useRouter: () => ({ push: jest.fn() }),
  usePathname: () => '/portfolio',
}))

jest.mock('@/utils/telemetry', () => ({
  trackEvent: jest.fn(),
}))

jest.mock('@/hooks/useFocusTrap', () => ({
  useFocusTrap: () => ({ current: null }),
}))

jest.mock('@/contexts/AuthSessionContext', () => ({
  useAuthSession: () => ({
    user: { tier: 'professional', is_verified: true },
    isAuthenticated: true,
  }),
}))

const clientAction = jest.fn()
const COMMANDS: PaletteCommand[] = [
  { id: 'action:open-client', label: 'Acme Holdings Client', category: 'action', action: clientAction },
]

const closePalette = jest.fn()
jest.mock('@/contexts/CommandPaletteContext', () => ({
  useCommandPaletteContext: () => ({
    isOpen: true,
    closePalette,
    getAllCommands: () => COMMANDS,
    recentIds: [],
    recordRecentCommand: jest.fn(),
  }),
}))

const mockTrack = trackEvent as jest.Mock

function eventProps(name: string): Record<string, unknown>[] {
  return mockTrack.mock.calls.filter(([event]) => event === name).map(([, props]) => props)
}

// jsdom has no scrollIntoView; the palette scrolls the selected row into view.
beforeAll(() => {
  Element.prototype.scrollIntoView = jest.fn()
})

describe('GlobalCommandPalette telemetry', () => {
  beforeEach(() => {
    mockTrack.mockClear()
    clientAction.mockClear()
  })

  it('palette_select sends query_length and not the typed search', () => {
    render(<GlobalCommandPalette />)
    const typed = 'Acme Hold'
    fireEvent.change(screen.getByRole('combobox'), { target: { value: typed } })
    fireEvent.keyDown(screen.getByRole('dialog'), { key: 'Enter' })

    const selects = eventProps('palette_select')
    expect(selects).toEqual([{ command: 'action:open-client', query_length: typed.length }])
    expect(selects[0]).not.toHaveProperty('query')
    expect(JSON.stringify(mockTrack.mock.calls)).not.toContain(typed)
    expect(clientAction).toHaveBeenCalledTimes(1)
  })

  it('palette_empty_search sends query_length and not the typed search', () => {
    render(<GlobalCommandPalette />)
    const typed = 'Zebra Payroll 4,512.09'
    fireEvent.change(screen.getByRole('combobox'), { target: { value: typed } })

    const empties = eventProps('palette_empty_search')
    expect(empties).toEqual([{ query_length: typed.length }])
    expect(empties[0]).not.toHaveProperty('query')
    expect(JSON.stringify(mockTrack.mock.calls)).not.toContain(typed)
  })

  it('palette_empty_search still waits for 3 characters', () => {
    render(<GlobalCommandPalette />)
    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'zq' } })
    expect(eventProps('palette_empty_search')).toEqual([])
  })
})
