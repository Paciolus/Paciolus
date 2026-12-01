/** Sprint 906: ?inquiry=Support and ?inquiry_type=organization both preselect the inquiry type. */
import { render, screen } from '@testing-library/react'
import ContactPage from '@/app/(marketing)/contact/page'

const params = new URLSearchParams()
jest.mock('next/navigation', () => ({ useSearchParams: () => params }))
jest.mock('@/utils/apiClient', () => ({ apiPost: jest.fn() }))
jest.mock('framer-motion', () => {
  const React = jest.requireActual('react')
  const strip = ({ initial: _i, animate: _a, exit: _e, transition: _t, variants: _v, whileHover: _wh, whileTap: _wt, ...rest }: Record<string, unknown>) => rest
  return {
    motion: new Proxy({}, { get: (_t, tag: string) => (props: Record<string, unknown>) => React.createElement(tag, strip(props)) }),
    AnimatePresence: ({ children }: { children: unknown }) => children,
  }
})


describe('contact inquiry preset', () => {
  afterEach(() => {
    params.delete('inquiry')
    params.delete('inquiry_type')
  })

  it('reads ?inquiry=Support', () => {
    params.set('inquiry', 'Support')
    render(<ContactPage />)
    expect(screen.getByLabelText(/Inquiry Type/)).toHaveValue('Support')
  })

  it('reads ?inquiry_type=organization regardless of case', () => {
    params.set('inquiry_type', 'organization')
    render(<ContactPage />)
    expect(screen.getByLabelText(/Inquiry Type/)).toHaveValue('Organization')
  })
})
