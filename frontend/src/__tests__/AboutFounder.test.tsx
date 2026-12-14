/**
 * Sprint 948: the About page names the person behind Paciolus (launch review SC-6).
 */
import React from 'react'
import AboutPage from '@/app/(marketing)/about/page'
import { render, screen } from '@/test-utils'

jest.mock('framer-motion', () => {
  const R = require('react')
  const strip = (tag: string) =>
    R.forwardRef(
      ({ initial, animate, exit, transition, variants, whileHover, whileInView, whileTap, viewport, layout, layoutId, ...rest }: any, ref: any) =>
        R.createElement(tag, { ...rest, ref })
    )
  return {
    motion: new Proxy({}, { get: (_: unknown, tag: string) => strip(tag) }),
    AnimatePresence: ({ children }: any) => children,
  }
})

jest.mock('next/image', () => ({
  __esModule: true,
  default: ({ src, alt, width, height, className }: any) => (
    <img src={src} alt={alt} width={width} height={height} className={className} />
  ),
}))

jest.mock('next/link', () => {
  return ({ children, href, ...rest }: any) => (
    <a href={href} {...rest}>
      {children}
    </a>
  )
})

describe('About page founder section', () => {
  it('names the founder with the credential beside the name', () => {
    render(<AboutPage />)
    expect(screen.getByRole('heading', { level: 2, name: 'Collin McGee, CPA' })).toBeInTheDocument()
    expect(screen.getByText('Founder')).toBeInTheDocument()
  })

  it('shows the founder photo with a descriptive alt text', () => {
    render(<AboutPage />)
    const photo = screen.getByAltText('Collin McGee, CPA, founder of Paciolus')
    expect(photo).toHaveAttribute('src', '/founder-collin-mcgee.jpg')
  })

  it('states the background exactly as approved', () => {
    render(<AboutPage />)
    expect(
      screen.getByText(/eight years at Deloitte on federal financial work, including audit evaluations of defaulted pension plans/)
    ).toBeInTheDocument()
    expect(screen.getByText(/every test names the rule it applies, so the judgment stays with you\./)).toBeInTheDocument()
  })
})
