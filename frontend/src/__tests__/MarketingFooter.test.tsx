/**
 * MarketingFooter component tests
 *
 * Tests: rendering footer links, brand section, disclaimer,
 * copyright, legal links, auth shortcuts.
 */
import { MarketingFooter } from '@/components/marketing/MarketingFooter'
import { render, screen } from '@/test-utils'

jest.mock('next/link', () => ({
  __esModule: true,
  default: ({ children, href, ...rest }: any) => <a href={href} {...rest}>{children}</a>,
}))

jest.mock('next/image', () => ({
  __esModule: true,
  default: ({ alt = '', ...props }: any) => <img alt={alt} {...props} />,
}))

describe('MarketingFooter', () => {
  it('renders footer element', () => {
    render(<MarketingFooter />)
    expect(screen.getByRole('contentinfo')).toBeInTheDocument()
  })

  it('renders Solutions section', () => {
    render(<MarketingFooter />)
    expect(screen.getByText('Solutions')).toBeInTheDocument()
  })

  it('renders Company section', () => {
    render(<MarketingFooter />)
    expect(screen.getByText('Company')).toBeInTheDocument()
  })

  it('renders Legal section', () => {
    render(<MarketingFooter />)
    expect(screen.getByText('Legal')).toBeInTheDocument()
  })

  it('renders Privacy Policy link', () => {
    render(<MarketingFooter />)
    const link = screen.getByText('Privacy Policy')
    expect(link.closest('a')).toHaveAttribute('href', '/privacy')
  })

  it('renders Terms of Service link', () => {
    render(<MarketingFooter />)
    const link = screen.getByText('Terms of Service')
    expect(link.closest('a')).toHaveAttribute('href', '/terms')
  })

  it('renders a Start free link to the Free plan (Sprint 903: a bare /register is not a trial)', () => {
    render(<MarketingFooter />)
    const link = screen.getByText('Start free')
    expect(link.closest('a')).toHaveAttribute('href', '/register')
  })

  it('renders Sign In link', () => {
    render(<MarketingFooter />)
    const link = screen.getByText('Sign In')
    expect(link.closest('a')).toHaveAttribute('href', '/login')
  })

  it('shows the upload line once, with its link, instead of the long storage paragraph (Sprint 950)', () => {
    render(<MarketingFooter />)
    expect(screen.getByText(/Your uploaded files are processed in memory and not kept after analysis\./)).toBeInTheDocument()
    expect(screen.queryByText(/We save your account/)).not.toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'See exactly what we keep' })).toHaveAttribute('href', '/trust#transparency')
  })

  it('lists every legal document and the Sources page', () => {
    render(<MarketingFooter />)
    for (const [name, href] of [
      ['Security Policy', '/security'],
      ['Data Handling', '/data-handling'],
      ['Subprocessors', '/subprocessors'],
      ['Sources & Methodology', '/sources'],
    ]) {
      expect(screen.getByRole('link', { name })).toHaveAttribute('href', href)
    }
  })

  it('states the division of responsibility (Sprint 861)', () => {
    render(<MarketingFooter />)
    expect(screen.getByText(/Paciolus is not a workpaper archive/)).toBeInTheDocument()
  })

  it('renders Pacioli motto', () => {
    render(<MarketingFooter />)
    expect(screen.getByText(/Particularis de Computis/)).toBeInTheDocument()
  })

  it('renders disclaimer text', () => {
    render(<MarketingFooter />)
    expect(screen.getByText(/data-analytics software for accounting and audit professionals/)).toBeInTheDocument()
  })

  it('renders copyright', () => {
    render(<MarketingFooter />)
    expect(screen.getByText(/Paciolus LLC/)).toBeInTheDocument()
  })
})
